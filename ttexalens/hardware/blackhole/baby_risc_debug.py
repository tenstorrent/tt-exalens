# SPDX-FileCopyrightText: (c) 2025 Tenstorrent AI ULC
#
# SPDX-License-Identifier: Apache-2.0

from contextlib import contextmanager
from typing import Callable

from ttexalens import util
from ttexalens.hardware.baby_risc_debug import (
    BabyRiscDebug,
    BabyRiscDebugHardware,
    COMMAND_DEBUG_MODE,
    REG_COMMAND,
    REG_COMMAND_ARG_0,
    REG_COMMAND_ARG_1,
    REG_COMMAND_RETURN_VALUE,
)
from ttexalens.hardware.baby_risc_info import BabyRiscInfo
from ttexalens.exceptions import TTException

CSR_CFG0 = 0x7C0

# Command register bits that only the Blackhole debug module has
COMMAND_READ_CSR = 0x00000200
COMMAND_WRITE_CSR = 0x00000400


def riscv_next_instruction_address(address: int, instruction: int, read_gpr: Callable[[int], int]) -> int | None:
    """
    Compute the address of the instruction that runs after a completed 32-bit RISC-V instruction.

    Args:
        address (int): Address of the completed instruction.
        instruction (int): Its encoding.
        read_gpr (Callable[[int], int]): Reads a general purpose register by index.

    Returns:
        int | None: The address, or None when it cannot be derived.
    """
    if instruction & 0b11 != 0b11:
        return None
    opcode = instruction & 0x7F
    rd = (instruction >> 7) & 0x1F
    funct3 = (instruction >> 12) & 0x7
    rs1 = (instruction >> 15) & 0x1F
    rs2 = (instruction >> 20) & 0x1F

    def sign_extend(value: int, bits: int) -> int:
        sign_bit = 1 << (bits - 1)
        return (value & (sign_bit - 1)) - (value & sign_bit)

    if opcode == 0x6F:
        offset = (
            (((instruction >> 31) & 0x1) << 20)
            | (((instruction >> 12) & 0xFF) << 12)
            | (((instruction >> 20) & 0x1) << 11)
            | (((instruction >> 21) & 0x3FF) << 1)
        )
        return (address + sign_extend(offset, 21)) & 0xFFFFFFFF
    if opcode == 0x67 and funct3 == 0:
        if rd == rs1 and rd != 0:
            return None
        offset = sign_extend((instruction >> 20) & 0xFFF, 12)
        return (read_gpr(rs1) + offset) & 0xFFFFFFFE
    if opcode == 0x63:
        a = read_gpr(rs1) & 0xFFFFFFFF
        b = read_gpr(rs2) & 0xFFFFFFFF
        signed_a = sign_extend(a, 32)
        signed_b = sign_extend(b, 32)
        if funct3 == 0:
            taken = a == b
        elif funct3 == 1:
            taken = a != b
        elif funct3 == 4:
            taken = signed_a < signed_b
        elif funct3 == 5:
            taken = signed_a >= signed_b
        elif funct3 == 6:
            taken = a < b
        elif funct3 == 7:
            taken = a >= b
        else:
            taken = False
        if taken:
            offset = (
                (((instruction >> 31) & 0x1) << 12)
                | (((instruction >> 7) & 0x1) << 11)
                | (((instruction >> 25) & 0x3F) << 5)
                | (((instruction >> 8) & 0xF) << 1)
            )
            return (address + sign_extend(offset, 13)) & 0xFFFFFFFF
        return (address + 4) & 0xFFFFFFFF
    return (address + 4) & 0xFFFFFFFF


class BlackholeBabyRiscDebugHardware(BabyRiscDebugHardware):
    def read_csr(self, csr_index: int) -> int:
        """
        Read a control and status register of a halted core through the debug module.
        Only the Blackhole debug module has this command.

        Args:
            csr_index (int): CSR number.

        Returns:
            int: Value of the CSR.
        """
        if util.TRACE_ENABLED:
            util.TRACE(f"  read_csr(0x{csr_index:03x})")
        self._riscv_write(REG_COMMAND_ARG_0, csr_index)
        self._riscv_write(REG_COMMAND, COMMAND_DEBUG_MODE + COMMAND_READ_CSR)
        return self._riscv_read(REG_COMMAND_RETURN_VALUE)

    def write_csr(self, csr_index: int, value: int) -> None:
        """
        Write a control and status register of a halted core through the debug module.
        Only the Blackhole debug module has this command.

        Args:
            csr_index (int): CSR number.
            value (int): Value to write.
        """
        if util.TRACE_ENABLED:
            util.TRACE(f"  write_csr(0x{csr_index:03x}, 0x{value:08x})")
        self._riscv_write(REG_COMMAND_ARG_1, value)
        self._riscv_write(REG_COMMAND_ARG_0, csr_index)
        self._riscv_write(REG_COMMAND, COMMAND_DEBUG_MODE + COMMAND_WRITE_CSR)


class BlackholeBabyRiscDebug(BabyRiscDebug):
    DEBUG_HARDWARE_CLASS = BlackholeBabyRiscDebugHardware

    # CSRs that firmware writes. The debug FLUSH command resets every CSR,
    # so these are read before it and written back after it.
    CSRS_RESTORED_AFTER_FLUSH: tuple[int, ...] = (CSR_CFG0,)

    def __init__(self, risc_info: BabyRiscInfo, enable_asserts: bool | None = None):
        super().__init__(risc_info, enable_asserts=enable_asserts)
        self._resume_fallback_warned = False

    def step(self):
        # There is a bug in hardware and for blackhole step should be executed twice
        super().step()
        super().step()

    def cont(self):
        # Resuming from an ebreak needs a FLUSH to the current PC: after a memory read through the debug
        # interface, a plain CONTINUE stops at the same ebreak again. The FLUSH resets every CSR, so the CSRs
        # that firmware writes are read before it and written back after it. See tt-exalens issue #1371.
        if self.is_halted() and self.is_ebreak_hit():
            assert self.debug_hardware is not None, "Debug hardware is not initialized"
            saved_csrs = self._read_saved_csrs()
            self._flush_and_restore_csrs(self.get_pc(), saved_csrs)
        super().cont()

    def _read_saved_csrs(self) -> dict[int, int]:
        assert isinstance(
            self.debug_hardware, BlackholeBabyRiscDebugHardware
        ), "Debug hardware is not initialized or is not a BlackholeBabyRiscDebugHardware"
        return {csr: self.debug_hardware.read_csr(csr) for csr in self.CSRS_RESTORED_AFTER_FLUSH}

    def _flush_and_restore_csrs(self, pc_address: int, saved_csrs: dict[int, int]) -> None:
        assert isinstance(
            self.debug_hardware, BlackholeBabyRiscDebugHardware
        ), "Debug hardware is not initialized or is not a BlackholeBabyRiscDebugHardware"
        self.debug_hardware.flush(pc_address)
        for csr, value in saved_csrs.items():
            self.debug_hardware.write_csr(csr, value)

    def _next_instruction_address(self) -> int:
        assert self.debug_hardware is not None, "Debug hardware is not initialized"
        address = self.debug_hardware.read_gpr(32)
        l1 = self.get_l1()
        if l1.contains_private_address(address):
            noc_address = l1.translate_to_noc_address(address)
            if noc_address is not None:
                instruction = self.location.noc_read32(noc_address)
                next_address = riscv_next_instruction_address(address, instruction, self.debug_hardware.read_gpr)
                if next_address is not None:
                    return next_address
        if util.WARN_ENABLED and not self._resume_fallback_warned:
            self._resume_fallback_warned = True
            util.WARN(
                f"{self.risc_info.risc_name} core at {self.location}: "
                f"cannot derive the instruction after 0x{address:08x}, resuming at the debug-bus PC"
            )
        return self.get_pc()

    @contextmanager
    def ensure_halted(self):
        if self.enable_asserts:
            self.assert_not_in_reset()
        self.assert_debug_hardware()
        assert self.debug_hardware is not None, "Debug hardware is not initialized"
        if self.debug_hardware.is_halted():
            yield
            return
        self.debug_hardware.halt()
        saved_csrs: dict[int, int] | None = None
        next_address: int | None = None
        try:
            saved_csrs = self._read_saved_csrs()
            next_address = self._next_instruction_address()
            yield
        finally:
            try:
                if saved_csrs is not None and next_address is not None:
                    self._flush_and_restore_csrs(next_address, saved_csrs)
            finally:
                self.debug_hardware.cont()

    def read_gpr(self, register_index: int) -> int:
        if register_index != 32:
            return super().read_gpr(register_index)
        else:
            assert self.noc_block.debug_bus is not None, "Debug bus is not initialized."
            return int(self.noc_block.debug_bus.read_signal(self.risc_info.risc_name + "_pc"))

    def read_memory_bytes(self, address: int, buffer: bytearray | memoryview, safe_mode: bool | None = None) -> None:
        self.assert_trisc2_address(address)
        super().read_memory_bytes(address, buffer, safe_mode=safe_mode)

    def write_memory_bytes(self, address: int, data: bytes | bytearray | memoryview, safe_mode: bool | None = None):
        super().write_memory_bytes(address, data, safe_mode=safe_mode)

    def assert_trisc2_address(self, address: int):
        if self.risc_info.risc_name == "trisc2" and address % 16 > 4:
            raise TTException(
                f"Accessing trisc2 private memory address 0x{address:08x} does not work due to blackhole bug. For more information see issue #528 in tt-exalens repo."
            )
