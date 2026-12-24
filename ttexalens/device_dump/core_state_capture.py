# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Callable

from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device_dump.dump import CaptureStatus
from ttexalens.device_dump.multi_tile_core_debug import MultiTileCoreDebug
from ttexalens.device_dump.niu_requests import NiuRequests
from ttexalens.device_dump.riscv_programs import PROGRAM_TIMEOUT, StoreStateProgram
from ttexalens.device_dump.utils import AddressRange, round_up, wait_until
from ttexalens.hardware.baby_risc_debug import BabyRiscDebug
from ttexalens.hardware.noc_block import NocBlock

if TYPE_CHECKING:
    from ttexalens.device import Device


@dataclass
class TileCore:
    """One core of one tile, and what the dump has of it. `status` is None while the core can still be captured:
    whoever finds out why it cannot sets the reason."""

    risc_debug: BabyRiscDebug
    status: CaptureStatus | None = None
    registers: dict[str, int] = field(default_factory=dict)
    private_memory: bytes | bytearray | memoryview | None = None


def block_cores(block: NocBlock) -> list[BabyRiscDebug]:
    """The block's baby RISC cores, as objects of the dump's own: the block's objects are left as they are. The
    dump's have the checks that are meant for interactive use switched off, because the dump asks a core only what
    its state allows, and each check costs reads of the device."""
    return [
        type(core)(core.baby_risc_info, enable_asserts=False)
        for core in block.all_riscs
        if isinstance(core, BabyRiscDebug)
    ]


class CoreStateCapture:
    """The cores named `core_names` on the tiles of one type. Each stores its own state, with the CSRs in `csrs`,
    through a StoreStateProgram: one program per core, in the tiles' L1 from `programs_address` on, with their
    variables from `variables_address` on, both addresses as the cores see L1. `read_memory` brings what the cores
    of each tile stored to the host.

    `tile_cores` has every core of every tile, in the order of the tiles. `cores_by_name` has, for each core name,
    that core on every tile, in the same order. The methods act only on the cores that have no status yet."""

    def __init__(
        self,
        device: Device,
        locations: list[OnChipCoordinate],
        core_names: list[str],
        csrs: dict[str, int],
        variables_address: int,
        programs_address: int,
        read_memory: Callable[[list[OnChipCoordinate], int, int], list[memoryview | CaptureStatus]],
    ):
        """`read_memory(locations, address, size)` returns the `size` bytes at `address` of each of these tiles, or
        why a tile has none."""
        self.debug = MultiTileCoreDebug(device)
        self.locations = locations
        self.csrs = csrs
        self.read_memory = read_memory
        self.tile_cores: list[TileCore] = []
        self.cores_by_name: dict[str, list[TileCore]] = {}
        for location in locations:
            for core in block_cores(device.get_block(location)):
                name = core.risc_info.risc_name
                if name not in core_names:
                    continue
                tile_core = TileCore(core)
                self.tile_cores.append(tile_core)
                if name not in self.cores_by_name:
                    self.cores_by_name[name] = []
                self.cores_by_name[name].append(tile_core)
        sizes = {name: StoreStateProgram.size(self.core(name)) for name in self.cores_by_name}
        self.programs_size = round_up(sum(sizes.values()), NiuRequests.SEND_ALIGNMENT)
        l1 = self.tile_cores[0].risc_debug.risc_info.l1
        assert l1.address.private_address is not None and l1.address.noc_address is not None
        # The cores reach L1 at its private address, the host and the NIU at its NoC address.
        self.noc_offset = l1.address.noc_address - l1.address.private_address
        self.variables_address = variables_address
        self.programs_address = programs_address
        self.programs: dict[str, StoreStateProgram] = {}
        address = programs_address
        for index, name in enumerate(self.cores_by_name):
            variables = variables_address + index * StoreStateProgram.VARIABLES_SIZE
            self.programs[name] = StoreStateProgram(device, self.core(name), address, variables, csrs)
            address += sizes[name]

    def core(self, name: str) -> BabyRiscDebug:
        """The core `name` of the first tile. It stands for that core on every tile where a program is laid out
        and where MultiTileCoreDebug acts on many tiles at once."""
        return self.cores_by_name[name][0].risc_debug

    def changed_addresses(self) -> list[AddressRange]:
        """The L1 of a tile that the programs change before the tile's L1 is captured, at its NoC address: their
        variables and each program's code."""
        variables_size = len(self.programs) * StoreStateProgram.VARIABLES_SIZE
        variables = AddressRange(self.noc_offset + self.variables_address, variables_size)
        code = [
            AddressRange(self.noc_offset + program.code_address, StoreStateProgram.CODE_SIZE)
            for program in self.programs.values()
        ]
        return [variables] + code

    def skip_tiles_without_captured_l1(self, tiles_with_captured_l1: set[OnChipCoordinate]) -> None:
        """Leaves out the cores with debug hardware on the other tiles, so that no program overwrites L1 that the
        dump does not have. The cores without debug hardware are in their program already."""
        for tile_core in self.tile_cores:
            core = tile_core.risc_debug
            if (
                tile_core.status is None
                and core.debug_hardware is not None
                and core.location not in tiles_with_captured_l1
            ):
                tile_core.status = CaptureStatus.TILE_L1_NOT_CAPTURED

    def load_programs(self) -> None:
        """Puts every core's program on the tiles."""
        tiles = self._tiles_to_capture()
        for program in self.programs.values():
            program.load(tiles)

    def halt(self) -> None:
        """Notes which cores with debug hardware are in reset, and halts the others, on all tiles at once."""
        for name, tile_cores in self.cores_by_name.items():
            if self.core(name).debug_hardware is None:
                continue
            for tile_core in tile_cores:
                if tile_core.status is None and tile_core.risc_debug.is_in_reset():
                    tile_core.status = CaptureStatus.CORE_IN_RESET
            running = [tile_core.risc_debug.location for tile_core in tile_cores if tile_core.status is None]
            self.debug.halt(running, self.core(name))

    def capture(self, interrupted_pc_csr: str, csrs_reset_by_flush: list[str]) -> None:
        """Every core stores its own state, and read_memory brings it to the host. The programs must be loaded
        (load_programs), the cores with debug hardware halted (halt) and those without it waiting in their program
        already; the debug hardware sends the halted cores to theirs. `interrupted_pc_csr` names the CSR that holds
        the pc of a core that an interrupt sent to its program. The debug hardware sends a core to its program with
        a flush, which resets `csrs_reset_by_flush`, so those are read through the debug hardware first."""
        for name, tile_cores in self.cores_by_name.items():
            if self.core(name).debug_hardware is None:
                continue
            for tile_core in tile_cores:
                if tile_core.status is not None:
                    continue
                if not tile_core.risc_debug.is_halted():
                    tile_core.status = CaptureStatus.NOT_HALTED
                else:
                    tile_core.registers["pc"] = tile_core.risc_debug.get_pc()
            ready = [tile_core for tile_core in tile_cores if tile_core.status is None]
            locations = [tile_core.risc_debug.location for tile_core in ready]
            for csr in csrs_reset_by_flush:
                for tile_core, value in zip(ready, self.debug.read_csr(locations, self.core(name), self.csrs[csr])):
                    tile_core.registers[csr] = value
            self.debug.continue_at(locations, self.core(name), self.programs[name].code_address)
        tiles = self._tiles_to_capture()
        for program in self.programs.values():
            program.let_cores_store_state(tiles)
        wait_until(
            lambda: all(
                self.programs[name].has_stored_state(tile_core.risc_debug.location)
                for name, tile_cores in self.cores_by_name.items()
                for tile_core in tile_cores
                if tile_core.status is None
            ),
            PROGRAM_TIMEOUT,
        )
        stored = dict(zip(tiles, self.read_memory(tiles, self.noc_offset + self.programs_address, self.programs_size)))

        for name, tile_cores in self.cores_by_name.items():
            program = self.programs[name]
            start = program.output_address - self.programs_address
            for location, tile_core in zip(self.locations, tile_cores):
                if tile_core.status is not None:
                    continue
                memory = stored[location]
                if isinstance(memory, CaptureStatus):
                    tile_core.status = memory
                    continue
                # A copy, because the tiles' next send overwrites what the host received.
                state = program.decode_state(bytes(memory[start : start + program.output_size]))
                if state is None:
                    tile_core.status = CaptureStatus.TIMED_OUT
                    continue
                state.registers["pc"] = state.registers[interrupted_pc_csr]
                tile_core.status = CaptureStatus.CAPTURED
                # What the debug hardware read before the flush replaces what the program stored after it.
                tile_core.registers = state.registers | tile_core.registers
                tile_core.private_memory = state.private_memory

    def _tiles_to_capture(self) -> list[OnChipCoordinate]:
        """The tiles that have a core without a status."""
        return [
            location
            for index, location in enumerate(self.locations)
            if any(tile_cores[index].status is None for tile_cores in self.cores_by_name.values())
        ]
