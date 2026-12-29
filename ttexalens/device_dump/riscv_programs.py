# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from dataclasses import dataclass
import struct
from typing import TYPE_CHECKING

from ttexalens.coordinate import OnChipCoordinate
from ttexalens.hardware.baby_risc_debug import BabyRiscDebug, get_register_index
from ttexalens.hardware.riscv_program_writer import RiscvProgramWriter

if TYPE_CHECKING:
    from ttexalens.device import Device

# The three words of a state program's variables.
VARIABLE_SAVED_T0 = 0
VARIABLE_SAVED_T1 = 4
VARIABLE_CONTINUE = 8

# What a state program stores at its output: x0-x31 first, then these.
OUTPUT_CSRS = 0x80
OUTPUT_DONE = 0x3FC
OUTPUT_PRIVATE_MEMORY = 0x400
DONE_MARKER = 0x5AFE0002

# Seconds the cores get to store their state, and to copy their tile's registers.
PROGRAM_TIMEOUT = 0.1

# The registers that the dump's programs use.
ZERO, A0 = get_register_index("zero"), get_register_index("a0")
T0, T1, T2, T3, T4, T5, T6 = (get_register_index(name) for name in ("t0", "t1", "t2", "t3", "t4", "t5", "t6"))


def code_bytes(instructions: list[int]) -> bytes:
    return struct.pack(f"<{len(instructions)}I", *instructions)


@dataclass
class Copy:
    """`size` bytes to copy. `source` and `destination` are addresses as whoever does the copy sees them."""

    source: int
    destination: int
    size: int


@dataclass
class CoreState:
    """What a core stored through its StoreStateProgram. `registers` holds x0-x31 and the program's CSRs."""

    registers: dict[str, int]
    private_memory: bytes | bytearray | memoryview


class StoreStateProgram:
    """The program with which a baby RISC core stores its own state in its tile's L1: x0-x31, the CSRs it is
    given and its private memory. Every register is stored as the code before the program had it, and the core
    reads its private memory correctly, which the debug hardware does not on every core (tt-exalens#528).

    The calls go in this order: load, then the cores are sent to `code_address` (MultiTileCoreDebug.continue_at for
    a halted core, a ProgramEntryInterrupt for a core without debug hardware), then let_cores_store_state,
    has_stored_state and decode_state. A core waits in the program, with its state untouched, until
    let_cores_store_state: it can be sent there before its tile's L1 is captured and store its state after."""

    CODE_SIZE = 512
    VARIABLES_SIZE = 12

    @staticmethod
    def size(core: BabyRiscDebug) -> int:
        """How many bytes of L1 the program of `core` takes: its code, then what the core stores."""
        private_memory = core.baby_risc_info.data_private_memory
        assert private_memory is not None
        return StoreStateProgram.CODE_SIZE + OUTPUT_PRIVATE_MEMORY + private_memory.size

    def __init__(self, device: Device, core: BabyRiscDebug, address: int, variables_address: int, csrs: dict[str, int]):
        """`core` is the core on one tile; the program is the same on every tile of that type. `address` and
        `variables_address` are addresses in L1 as the core sees it. The VARIABLES_SIZE bytes of variables must be
        below 0x800: the program reaches them relative to x0, the only register it may use before it has saved
        one. `csrs` are the CSRs to store, each name with its number. CODE_SIZE limits how many `csrs` there can
        be."""
        private_memory = core.baby_risc_info.data_private_memory
        l1 = core.risc_info.l1
        assert private_memory is not None and private_memory.address.private_address is not None
        assert l1.address.private_address is not None and l1.address.noc_address is not None
        self.device = device
        self.code_address = address
        self.variables_address = variables_address
        self.csrs = csrs
        self.output_address = address + self.CODE_SIZE
        self.output_size = self.size(core) - self.CODE_SIZE
        self.private_memory_size = private_memory.size
        # The host reaches L1 at its NoC address, the core at its private address.
        self.noc_offset = l1.address.noc_address - l1.address.private_address

        writer = RiscvProgramWriter(self.code_address)
        # The core arrives with every register intact; it saves t0 and t1 and waits for the host.
        writer.append_sw(T0, ZERO, variables_address + VARIABLE_SAVED_T0)
        writer.append_sw(T1, ZERO, variables_address + VARIABLE_SAVED_T1)
        wait = writer.current_address
        # Invalidates Blackhole's L1 cache to read what the NoC wrote: tt-metal tt_metal/hw/inc/internal/tt-1xx/cache.h.
        writer.append_fence()
        writer.append_lw(T1, ZERO, variables_address + VARIABLE_CONTINUE)
        writer.append_beq(wait - writer.current_address, T1, ZERO)

        writer.append_load_constant_to_register(T0, self.output_address)
        for register in range(32):
            if register not in (T0, T1):
                writer.append_sw(register, T0, 4 * register)
        writer.append_lw(T1, ZERO, variables_address + VARIABLE_SAVED_T0)
        writer.append_sw(T1, T0, 4 * T0)
        writer.append_lw(T1, ZERO, variables_address + VARIABLE_SAVED_T1)
        writer.append_sw(T1, T0, 4 * T1)
        for slot, csr in enumerate(csrs.values()):
            writer.append_csrrs(T1, csr, ZERO)
            writer.append_sw(T1, T0, OUTPUT_CSRS + 4 * slot)

        writer.append_load_constant_to_register(T2, private_memory.address.private_address)
        writer.append_load_constant_to_register(T3, self.output_address + OUTPUT_PRIVATE_MEMORY)
        writer.append_load_constant_to_register(T4, private_memory.size // 4)
        copy = writer.current_address
        writer.append_lw(T1, T2, 0)
        writer.append_sw(T1, T3, 0)
        writer.append_addi(T2, T2, 4)
        writer.append_addi(T3, T3, 4)
        writer.append_addi(T4, T4, -1)
        writer.append_bne(copy - writer.current_address, T4, ZERO)

        writer.append_load_constant_to_register(T1, DONE_MARKER)
        writer.append_sw(T1, T0, OUTPUT_DONE)
        writer.append_while_true()
        self.code = writer.instructions
        assert 4 * len(self.code) <= self.CODE_SIZE

    def load(self, locations: list[OnChipCoordinate]) -> None:
        """Puts the program on these tiles. A core that is sent to it waits there until let_cores_store_state."""
        variables = self.noc_offset + self.variables_address
        self.device.noc_write32_to_locations(locations, variables + VARIABLE_CONTINUE, 0, safe_mode=False)
        self.device.noc_write_to_locations(
            locations, self.noc_offset + self.code_address, code_bytes(self.code), safe_mode=False
        )

    def let_cores_store_state(self, locations: list[OnChipCoordinate]) -> None:
        """Lets the cores that wait in the program on these tiles store their state at `output_address`."""
        done = self.noc_offset + self.output_address + OUTPUT_DONE
        self.device.noc_write32_to_locations(locations, done, 0, safe_mode=False)
        self.device.noc_write32_to_locations(
            locations, self.noc_offset + self.variables_address + VARIABLE_CONTINUE, 1, safe_mode=False
        )

    def has_stored_state(self, location: OnChipCoordinate) -> bool:
        done = self.device.noc_read32(location, self.noc_offset + self.output_address + OUTPUT_DONE, safe_mode=False)
        return done == DONE_MARKER

    def decode_state(self, output: bytes | bytearray | memoryview) -> CoreState | None:
        """Decodes the `output_size` bytes a core stored at `output_address`. Returns None if the core did not
        finish storing them."""
        words = struct.unpack_from(f"<{OUTPUT_PRIVATE_MEMORY // 4}I", output)
        if words[OUTPUT_DONE // 4] != DONE_MARKER:
            return None
        registers = {f"x{register}": words[register] for register in range(32)}
        registers.update({name: words[OUTPUT_CSRS // 4 + slot] for slot, name in enumerate(self.csrs)})
        private_memory = output[OUTPUT_PRIVATE_MEMORY : OUTPUT_PRIVATE_MEMORY + self.private_memory_size]
        return CoreState(registers, private_memory)


def copy_registers_code(copies: list[Copy]) -> list[int]:
    """Code with which a core copies registers of its tile into the tile's L1, 4 bytes at a time."""
    writer = RiscvProgramWriter(0)
    for copy in copies:
        writer.append_load_constant_to_register(T0, copy.source)
        writer.append_load_constant_to_register(T1, copy.destination)
        writer.append_load_constant_to_register(T2, copy.size // 4)
        one_word = writer.current_address
        writer.append_lw(T3, T0, 0)
        writer.append_sw(T3, T1, 0)
        writer.append_addi(T0, T0, 4)
        writer.append_addi(T1, T1, 4)
        writer.append_addi(T2, T2, -1)
        writer.append_bne(one_word - writer.current_address, T2, ZERO)
    return writer.instructions


def run_once_code(code: list[int], done_address: int) -> list[int]:
    """Code with which a core runs `code` once and then stores DONE_MARKER at `done_address` and waits. It goes to
    L1 right after the word at `done_address`; `code` must be position-independent."""
    writer = RiscvProgramWriter(done_address + 4)
    writer.instructions += code
    writer.append_load_constant_to_register(T0, done_address)
    writer.append_load_constant_to_register(T1, DONE_MARKER)
    writer.append_sw(T1, T0, 0)
    writer.append_while_true()
    return writer.instructions
