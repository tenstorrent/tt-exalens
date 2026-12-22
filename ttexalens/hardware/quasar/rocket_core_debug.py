# SPDX-FileCopyrightText: © 2025 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0

from contextlib import contextmanager
from typing import Any, Callable, Generator
import time

from ttexalens import util
from ttexalens.exceptions import RiscHaltError, TTException
from ttexalens.hardware.baby_risc_info import BabyRiscInfo
from ttexalens.hardware.rocket_core_debug import RocketCoreDebug, TIMEOUT
from ttexalens.register_store import RegisterStore

# RISC-V Debug Spec 0.13 — DMCONTROL bit fields
DMACTIVE = 1 << 0
RESUMEREQ = 1 << 30
HALTREQ = 1 << 31

# SMN_RISC_RESET_REG bit 17: debug module out-of-reset (active-low, 0 = in reset)
DM_OUT_OF_RESET_BIT = 1 << 17

# Abstract command (COMMAND) — Access Register, 64-bit, transfer=1, write=0, regno=dpc (0x7B1)
ABSTRACTS_BUSY = 1 << 12
ABSTRACTS_CMDERR_MASK = 0x7 << 8  # ABSTRACTCS[10:8], write-1-to-clear
CMD_READ_DPC = (3 << 20) | (1 << 17) | 0x7B1

# Debugging instructions
INSN_CSRR_X5_DPC = 0x7B1022F3  # csrrs x5, dpc, x0
INSN_EBREAK = 0x00100073  # ebreak
INSN_CSRSI_DCSR_STEP = 0x7B026073  # csrrsi x0, dcsr, 4
INSN_CSRCI_DCSR_STEP = 0x7B027073  # csrrci x0, dcsr, 4
INSN_CSRW_DPC_X5 = 0x7B129073  # csrrw x0, dpc, x5
INSN_CSRRS_DCSR_X5 = 0x7B02A073  # csrrs x0, dcsr, x5
INSN_CSRR_X5_DCSR = 0x7B0022F3  # csrrs x5, dcsr, x0

DCSR_EBREAKM = 1 << 15
DCSR_CAUSE_MASK = 0x7 << 6
DCSR_CAUSE_EBREAK = 1 << 6

# funct3 of the Zicsr instructions
FUNCT3_CSRRW = 0b001
FUNCT3_CSRRS = 0b010

# dscratch0 and dscratch1: the debug ROM keeps the hart's s0/s1 and its own pointer in them
DEBUG_ROM_CSRS = (0x7B2, 0x7B3)

# Access Register abstract command, 64-bit, postexec=1, no register transfer.
CMD_EXEC_PROGBUF = (3 << 20) | (1 << 18)

DMSTATUS_ANYHALTED = 1 << 8
DMSTATUS_ANYRESUMEACK = 1 << 16
# Access Register abstract command for 64-bit GPRs (regno = 0x1000 + index).
GPR_REGNO_BASE = 0x1000
CMD_READ_GPR_BASE = (3 << 20) | (1 << 17) | GPR_REGNO_BASE
CMD_WRITE_GPR_BASE = (3 << 20) | (1 << 17) | (1 << 16) | GPR_REGNO_BASE
SCRATCH_GPR_INDEX = 5  # x5, saved and restored around the program-buffer CSR accesses

# System Bus Access Control and Status (SBCS) fields.
SBCS_SBBUSY = 1 << 21
SBCS_SBREADONADDR = 1 << 20
SBCS_SBACCESS_32 = 2 << 17
SBCS_SBERROR_MASK = 0x7 << 12
SBCS_SBBUSYERROR = 1 << 22


def csr_instruction(funct3: int, rd: int, csr_index: int, rs1: int) -> int:
    """Encode a Zicsr instruction (SYSTEM opcode)."""
    return (csr_index << 20) | (rs1 << 15) | (funct3 << 12) | (rd << 7) | 0b1110011


class QuasarRocketCoreDebug(RocketCoreDebug):
    def __init__(self, risc_info: BabyRiscInfo, register_store: RegisterStore, enable_asserts: bool = True):
        super().__init__(risc_info, enable_asserts=enable_asserts)
        self.register_store = register_store

    def _validate_safe_access(self, address: int, size_bytes: int, is_write: bool = False) -> None:
        # Rocket cores have no private memory map yet.
        pass

    def is_in_reset(self) -> bool:
        reset_bit = 1 << self.baby_risc_info.reset_flag_shift
        value = self.register_store.read_register("SMN_RISC_RESET_REG")
        return not bool(value & reset_bit)

    def set_reset_signal(self, value: bool) -> None:
        reset_bit = 1 << self.baby_risc_info.reset_flag_shift
        current = self.register_store.read_register("SMN_RISC_RESET_REG")
        # TODO: #1190
        if value and current & reset_bit and not self.is_debug_module_in_reset(current):
            assert not self.is_halted(), "Cannot set reset signal while core is halted"
        new_value = (current & ~reset_bit) if value else (current | reset_bit)
        self.register_store.write_register("SMN_RISC_RESET_REG", new_value)

    def set_reset_signal_with_ebreak_enabled(self, value: bool, timeout: int = TIMEOUT) -> None:
        """Setting reset signal with enabling ebreak."""
        if value:
            self.set_reset_signal(True)
            return
        self.ensure_debug_module_is_active()
        reset_bit = 1 << self.baby_risc_info.reset_flag_shift
        hartsel = self.baby_risc_info.risc_id << 16
        # Stage halt request
        self.register_store.write_register("TT_DEBUG_MODULE_APB_DMCONTROL", DMACTIVE | hartsel | HALTREQ)
        try:
            # Take risc out of reset
            current = self.register_store.read_register("SMN_RISC_RESET_REG")
            self.register_store.write_register("SMN_RISC_RESET_REG", current | reset_bit)
            start_time = time.time()
            while not self.is_halted():
                if time.time() - start_time > timeout:
                    raise RiscHaltError(self.risc_location.risc_name, self.risc_location.location)
                time.sleep(0.01)
            self._write_csr_through_debug_module(DCSR_EBREAKM, INSN_CSRRS_DCSR_X5)
        finally:
            self.register_store.write_register("TT_DEBUG_MODULE_APB_DMCONTROL", DMACTIVE | hartsel)
        self.cont()

    def is_debug_module_in_reset(self, value: int | None = None) -> bool:
        if value is None:
            value = self.register_store.read_register("SMN_RISC_RESET_REG")
        return not bool(value & DM_OUT_OF_RESET_BIT)

    def _wait_for_debug_module_to_be_active(self, timeout=TIMEOUT) -> None:
        start_time = time.time()
        while self.register_store.read_register("TT_CLUSTER_CTRL_DEBUG_DMACTIVE") != 1:
            if time.time() - start_time > timeout:
                raise Exception("Timeout waiting for debug module to be active")
            time.sleep(0.01)
        # Acknowledge that debug module is active
        self.register_store.write_register("TT_CLUSTER_CTRL_DEBUG_DMACTIVEACK", 1)

    def take_debug_module_out_of_reset(self, value: int | None = None) -> None:
        if value is None:
            value = self.register_store.read_register("SMN_RISC_RESET_REG")
        self.register_store.write_register("SMN_RISC_RESET_REG", value | DM_OUT_OF_RESET_BIT)
        self.register_store.write_register("TT_DEBUG_MODULE_APB_DMCONTROL", 1)
        self._wait_for_debug_module_to_be_active()
        assert not self.is_debug_module_in_reset(), "Debug module should be out of reset"

    def ensure_debug_module_is_active(self) -> None:
        """Bring the debug module out of reset if it is not already"""
        value = self.register_store.read_register("SMN_RISC_RESET_REG")
        if self.is_debug_module_in_reset(value):
            self.take_debug_module_out_of_reset(value)

    def is_halted(self) -> bool:
        self.ensure_debug_module_is_active()
        haltsummary = self.register_store.read_register("TT_DEBUG_MODULE_APB_HALTSUMMARY0")
        return bool(haltsummary & (1 << self.baby_risc_info.risc_id))

    def is_ebreak_hit(self) -> bool:
        if not self.is_halted():
            return False
        dcsr = self._read_csr_through_debug_module(INSN_CSRR_X5_DCSR)
        return dcsr & DCSR_CAUSE_MASK == DCSR_CAUSE_EBREAK

    def halt(self) -> None:
        self.ensure_debug_module_is_active()
        if self.is_halted():
            util.WARN(f"Halt: {self.risc_location.risc_name} at {self.risc_location.location} is already halted")
            return
        hartsel = self.baby_risc_info.risc_id << 16
        self.register_store.write_register("TT_DEBUG_MODULE_APB_DMCONTROL", DMACTIVE | hartsel | HALTREQ)
        self.register_store.write_register("TT_DEBUG_MODULE_APB_DMCONTROL", DMACTIVE | hartsel)
        if not self.is_halted():
            raise RiscHaltError(self.risc_location.risc_name, self.risc_location.location)

    def cont(self) -> None:
        self.ensure_debug_module_is_active()
        if not self.is_halted():
            util.WARN(f"Continue: {self.risc_location.risc_name} at {self.risc_location.location} is already running")
            return
        self._step_over_ebreak()
        hartsel = self.baby_risc_info.risc_id << 16
        self.register_store.write_register("TT_DEBUG_MODULE_APB_DMCONTROL", DMACTIVE | hartsel | RESUMEREQ)
        self.register_store.write_register("TT_DEBUG_MODULE_APB_DMCONTROL", DMACTIVE | hartsel)

    @contextmanager
    def ensure_halted(self) -> Generator[None, Any, None]:
        was_halted = self.is_halted()
        if not was_halted:
            self.halt()
        try:
            yield
        finally:
            if not was_halted:
                self.cont()

    def step(self) -> None:
        """Execute a single instruction on the hart, then re-enter Debug Mode."""
        self.ensure_debug_module_is_active()
        assert self.is_halted(), "Hart must be halted before single-stepping"
        self._step_over_ebreak()
        self._set_single_step(True)
        hartsel = self.baby_risc_info.risc_id << 16
        self.register_store.write_register("TT_DEBUG_MODULE_APB_DMCONTROL", DMACTIVE | hartsel | RESUMEREQ)
        self.register_store.write_register("TT_DEBUG_MODULE_APB_DMCONTROL", DMACTIVE | hartsel)
        self._wait_for_step_to_complete()
        self._set_single_step(False)

    def _set_single_step(self, enable: bool) -> None:
        """Set or clear dcsr.step atomically via a single program-buffer instruction."""
        insn = INSN_CSRSI_DCSR_STEP if enable else INSN_CSRCI_DCSR_STEP
        self._execute_program_buffer(insn, INSN_EBREAK)

    def _wait_for_step_to_complete(self, timeout: int = TIMEOUT) -> None:
        """Wait until the hart has resumed (acknowledged the step) and halted again."""
        start_time = time.time()
        while True:
            dmstatus = self.register_store.read_register("TT_DEBUG_MODULE_APB_DMSTATUS")
            if (dmstatus & DMSTATUS_ANYRESUMEACK) and (dmstatus & DMSTATUS_ANYHALTED):
                return
            if time.time() - start_time > timeout:
                raise Exception(f"Timeout waiting for single step to complete (dmstatus=0x{dmstatus:x})")
            time.sleep(0.01)

    def _step_over_ebreak(self) -> None:
        """Move PC past ebreak the hart halted on, otherwise resuming would execute it again."""
        if not self.is_ebreak_hit():
            return
        pc = self._read_pc_through_debug_module()
        if self.read_memory(pc) == INSN_EBREAK:
            self._write_csr_through_debug_module(pc + 4, INSN_CSRW_DPC_X5)

    def get_pc(self) -> int:
        # When the hart is halted it is parked in the debug ROM, so the write-back
        # PC tap no longer reflects the program PC (it shows the debug-ROM park
        # loop). In that case read the saved PC (dpc) through the debug module.
        if not self.is_debug_module_in_reset() and self.is_halted():
            return self._read_pc_through_debug_module()
        assert (
            self.register_store.read_register("TT_CLUSTER_CTRL_WB_PC_CTRL") == 1
        ), "WB PC control has to be enabled to read PC"
        return self.register_store.read_register(f"TT_CLUSTER_CTRL_WB_PC_REG_C{self.baby_risc_info.risc_id}")

    def read_gpr(self, register_index: int) -> int:
        """Read a general purpose register (x0-x31), or the program counter (index 32)."""
        if not 0 <= register_index <= 32:
            raise ValueError(f"Invalid register index {register_index}. Must be between 0 and 32.")
        # Reading GPR with index 32 returns PC to align with other architectures
        if register_index == 32:
            return self.get_pc()
        else:
            return self._read_gpr_via_debug_module(register_index)

    def write_gpr(self, register_index: int, value: int) -> None:
        """Write a general purpose register (x0-x31), or the program counter (index 32).
        Writing index 32 sets dpc (where the hart resumes).
        """
        if not 0 <= register_index <= 32:
            raise ValueError(f"Invalid register index {register_index}. Must be between 0 and 32.")
        if not 0 <= value <= 0xFFFFFFFFFFFFFFFF:
            raise ValueError(f"Value out of range: 0x{value:x}. Must fit within 64 bits.")
        if register_index == 32:
            self._write_csr_through_debug_module(value, INSN_CSRW_DPC_X5)
        else:
            self._write_gpr_via_debug_module(register_index, value)

    def read_csr(self, csr_index: int) -> int:
        """
        Read a CSR by running csrrs x5, csr, x0 in the program buffer. A running core is halted for the access.
        Raises TTException if the CSR is not implemented, which makes the instruction trap.
        """
        self._validate_rocket_csr_index(csr_index)
        return self._read_csr_through_debug_module(csr_instruction(FUNCT3_CSRRS, SCRATCH_GPR_INDEX, csr_index, 0))

    def write_csr(self, csr_index: int, value: int) -> None:
        """
        Write a CSR by running csrrw x0, csr, x5 in the program buffer. A running core is halted for the access.
        Raises TTException if the CSR is not implemented or is read-only, which makes the instruction trap.
        """
        self._validate_rocket_csr_index(csr_index)
        if not 0 <= value <= 2**64 - 1:
            raise ValueError(f"Value out of range: 0x{value:x}. Must fit within 64 bits.")
        self._write_csr_through_debug_module(value, csr_instruction(FUNCT3_CSRRW, 0, csr_index, SCRATCH_GPR_INDEX))

    def _validate_rocket_csr_index(self, csr_index: int) -> None:
        self._validate_csr_index(csr_index)
        if csr_index in DEBUG_ROM_CSRS:
            raise TTException(f"CSR 0x{csr_index:03x} cannot be accessed: the debug ROM uses dscratch0 and dscratch1.")

    def _abstract_wait_not_busy(self, timeout: int = TIMEOUT) -> int:
        """Poll ABSTRACTCS until the abstract command engine is idle. Return the command error code."""
        start_time = time.time()
        while True:
            value = self.register_store.read_register("TT_DEBUG_MODULE_APB_ABSTRACTCS")
            if not (value & ABSTRACTS_BUSY):
                cmderr = (value >> 8) & 0x7
                return cmderr
            if time.time() - start_time > timeout:
                raise Exception("Timeout waiting for abstract command to complete")
            time.sleep(0.01)

    def _execute_abstract_command(self, command: int, prepare: Callable[[], None] | None = None) -> None:
        """Run an abstract COMMAND with the full handshake."""
        self.ensure_debug_module_is_active()
        with self.ensure_halted():
            self._abstract_wait_not_busy()  # Enusre idle before issuing a new command
            # Abstract commands run on the hart that DMCONTROL selects, and another core's halt or continue changes it
            hartsel = self.baby_risc_info.risc_id << 16
            self.register_store.write_register("TT_DEBUG_MODULE_APB_DMCONTROL", DMACTIVE | hartsel)
            self.register_store.write_register(
                "TT_DEBUG_MODULE_APB_ABSTRACTCS", ABSTRACTS_CMDERR_MASK
            )  # Clear any sticky cmderr
            # Run prerequisite steps
            if prepare is not None:
                prepare()
            self.register_store.write_register("TT_DEBUG_MODULE_APB_COMMAND", command)
            cmderr = self._abstract_wait_not_busy()  # Wait for completion and get cmderr
            if cmderr != 0:
                raise TTException(f"Abstract command 0x{command:x} failed with command error {cmderr}")

    def _execute_program_buffer(self, insn0: int, insn1: int) -> None:
        """Stage two instructions into the program buffer and execute them."""

        def stage_progbuf() -> None:
            self.register_store.write_register("TT_DEBUG_MODULE_APB_PROGBUF0", insn0)
            self.register_store.write_register("TT_DEBUG_MODULE_APB_PROGBUF1", insn1)

        self._execute_abstract_command(CMD_EXEC_PROGBUF, stage_progbuf)

    def _read_gpr_via_debug_module(self, index: int) -> int:
        """Read a 64-bit general purpose register via the Access Register abstract command."""
        self._execute_abstract_command(CMD_READ_GPR_BASE + index)
        low = self.register_store.read_register("TT_DEBUG_MODULE_APB_DATA0")
        high = self.register_store.read_register("TT_DEBUG_MODULE_APB_DATA1")
        return (high << 32) | low

    def _write_gpr_via_debug_module(self, index: int, value: int) -> None:
        """Write a 64-bit general purpose register via the Access Register abstract command."""

        # Value to write: LSB -> DATA0, MSB -> DATA1
        def stage_value() -> None:
            self.register_store.write_register("TT_DEBUG_MODULE_APB_DATA0", value & 0xFFFFFFFF)
            self.register_store.write_register("TT_DEBUG_MODULE_APB_DATA1", (value >> 32) & 0xFFFFFFFF)

        self._execute_abstract_command(CMD_WRITE_GPR_BASE + index, stage_value)

    def _read_csr_through_debug_module(self, read_csr_insn: int) -> int:
        """Run a CSR instruction that reads into x5 in the program buffer and return x5. x5 keeps its value."""
        with self.ensure_halted():
            saved_x5 = self._read_gpr_via_debug_module(SCRATCH_GPR_INDEX)
            try:
                self._execute_program_buffer(read_csr_insn, INSN_EBREAK)
                return self._read_gpr_via_debug_module(SCRATCH_GPR_INDEX)
            finally:
                self._write_gpr_via_debug_module(SCRATCH_GPR_INDEX, saved_x5)

    def _write_csr_through_debug_module(self, value: int, write_csr_insn: int) -> None:
        """Run a CSR instruction that writes from x5 in the program buffer, with value in x5. x5 keeps its value."""
        with self.ensure_halted():
            saved_x5 = self._read_gpr_via_debug_module(SCRATCH_GPR_INDEX)
            try:
                self._write_gpr_via_debug_module(SCRATCH_GPR_INDEX, value)
                self._execute_program_buffer(write_csr_insn, INSN_EBREAK)
            finally:
                self._write_gpr_via_debug_module(SCRATCH_GPR_INDEX, saved_x5)

    def _read_pc_through_debug_module(self) -> int:
        """Read the program counter (dpc) of a halted hart through the debug module."""
        return self._read_csr_through_debug_module(INSN_CSRR_X5_DPC)

    def _sba_wait_not_busy(self, timeout: int = TIMEOUT) -> None:
        """Poll SBCS until the system bus manager is idle. Raise on timeout."""
        start_time = time.time()
        while self.register_store.read_register("TT_DEBUG_MODULE_APB_SBCS") & SBCS_SBBUSY:
            if time.time() - start_time > timeout:
                raise Exception("Timeout waiting for system bus access")
            time.sleep(0.01)

    def _read_word(self, address: int) -> int:
        """Read a single 32-bit word via System Bus Access. Address must be 4-byte aligned."""
        assert address % 4 == 0, f"Address 0x{address:x} is not 4-byte aligned"
        self.ensure_debug_module_is_active()
        self._sba_wait_not_busy()
        self.register_store.write_register(
            "TT_DEBUG_MODULE_APB_SBCS",
            SBCS_SBACCESS_32 | SBCS_SBREADONADDR | SBCS_SBERROR_MASK | SBCS_SBBUSYERROR,
        )
        self.register_store.write_register("TT_DEBUG_MODULE_APB_SBADDR0", address)
        return self.register_store.read_register("TT_DEBUG_MODULE_APB_SBDATA0")

    def _write_word(self, address: int, data: int) -> None:
        """Write a single 32-bit word via System Bus Access. Address must be 4-byte aligned."""
        assert address % 4 == 0, f"Address 0x{address:x} is not 4-byte aligned"
        self.ensure_debug_module_is_active()
        self._sba_wait_not_busy()
        self.register_store.write_register(
            "TT_DEBUG_MODULE_APB_SBCS",
            SBCS_SBACCESS_32 | SBCS_SBERROR_MASK | SBCS_SBBUSYERROR,
        )
        self.register_store.write_register("TT_DEBUG_MODULE_APB_SBADDR0", address)
        self.register_store.write_register("TT_DEBUG_MODULE_APB_SBDATA0", data)

    def set_code_start_address(self, address: int | None) -> None:
        # WORKAROUND: the reset vector that holds the code start address is an 8-byte register, and on the emulator
        # writing it as two 4-byte halves (which RegisterStore.write_register does) has no effect. Until 8-byte
        # registers are handled properly, read and write it here in one 8-byte (bulk) NOC access.
        address = address if address is not None else 0
        register_name = self.baby_risc_info.code_start_address_register
        assert register_name is not None
        register = self.register_store.get_register_description(register_name)
        noc_address = register.noc_address
        assert noc_address is not None
        if address < 0 or ((address << register.shift) & ~register.mask) != 0:
            raise ValueError(f"Code start address {address:#x} does not fit in {register_name}.")
        location = self.register_store.location
        old_data = bytearray(register.size)
        location.noc_read(noc_address, old_data, register.noc_id, register_access=False)
        old_value = int.from_bytes(old_data, byteorder="little")
        if (old_value & register.mask) >> register.shift != address:
            new_value = (old_value & ~register.mask) | (address << register.shift)
            new_data = new_value.to_bytes(register.size, byteorder="little")
            location.noc_write(noc_address, new_data, register.noc_id, register_access=False)

    @contextmanager
    def ensure_private_memory_access(self) -> Generator[None, Any, None]:
        # Memory is accessed through SBA, which doesn't need the core, and a core in reset can't be halted
        if self.is_in_reset():
            yield
        else:
            with self.ensure_halted():
                yield
