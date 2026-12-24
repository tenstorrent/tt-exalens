# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from typing import TYPE_CHECKING

from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device_dump.core_state_capture import TileCore
from ttexalens.device_dump.dump import CaptureStatus
from ttexalens.device_dump.multi_tile_core_debug import MultiTileCoreDebug
from ttexalens.device_dump.riscv_programs import DONE_MARKER, code_bytes, run_once_code
from ttexalens.device_dump.utils import AddressRange, register_address, round_up, wait_until
from ttexalens.exceptions import TTException
from ttexalens.hardware.baby_risc_debug import BabyRiscDebug
from ttexalens.hardware.riscv_program_writer import RiscvProgramWriter

if TYPE_CHECKING:
    from ttexalens.device import Device


class HelperCores:
    """One core per Tensix tile, the same core on every tile, that does the dump's other work on its tile: it runs
    code that the host gives it (`run`). `tiles` are the tiles where it can: where it stored its state, so it waits
    at the end of its state program, and where release_from_reset took it out of reset."""

    # Every program gets L1 of its own, in whole blocks of this many bytes: a core can keep running what it fetched
    # from L1 before the host wrote other code there.
    CODE_ALIGNMENT = 64

    def __init__(self, device: Device, cores: list[TileCore], first_program_address: int):
        """`cores` is the helper core of every Tensix tile, as the capture of the cores' state has it. Its programs
        go to L1 from `first_program_address` up to the end of L1, each to an address of its own."""
        self.core = cores[0].risc_debug
        l1 = self.core.risc_info.l1
        assert l1.address.private_address is not None and l1.address.noc_address is not None
        self.device = device
        self.debug = MultiTileCoreDebug(device)
        self.cores = cores
        self.next_program_address = round_up(first_program_address, self.CODE_ALIGNMENT)
        self.l1_end = l1.address.private_address + l1.size
        # The host reaches L1 at its NoC address, the core at its private address.
        self.noc_offset = l1.address.noc_address - l1.address.private_address
        # The word that each core taken out of reset had at its start address.
        self.original_start_word: dict[BabyRiscDebug, int] = {}

    @property
    def tiles(self) -> list[OnChipCoordinate]:
        return [
            tile_core.risc_debug.location
            for tile_core in self.cores
            if tile_core.status == CaptureStatus.CAPTURED or tile_core.risc_debug in self.original_start_word
        ]

    def changed_addresses(self) -> list[AddressRange]:
        """The registers of a Tensix tile that release_from_reset changes."""
        return [AddressRange(register_address(self.core.register_store, "RISCV_DEBUG_REG_SOFT_RESET_0"), 4)]

    def release_from_reset(self, tiles_with_captured_l1: set[OnChipCoordinate]) -> None:
        """Takes the core out of reset on the tiles where it is in reset and whose L1 reached the host, so that it
        can do the dump's work there as well: each starts in a loop at its start address. A core in reset has no
        state to lose. return_to_reset undoes it."""
        for tile_core in self.cores:
            core = tile_core.risc_debug
            if tile_core.status != CaptureStatus.CORE_IN_RESET or core.location not in tiles_with_captured_l1:
                continue
            start = self._start_address(core)
            self.original_start_word[core] = self.device.noc_read32(core.location, start, safe_mode=False)
            self.device.noc_write32(core.location, start, RiscvProgramWriter.generate_jal(0), safe_mode=False)
            core.set_reset_signal(False)

    def return_to_reset(self) -> None:
        for core, start_word in self.original_start_word.items():
            core.set_reset_signal(True)
            self.device.noc_write32(core.location, self._start_address(core), start_word, safe_mode=False)

    def run(self, code: list[int], locations: list[OnChipCoordinate], timeout: float) -> list[OnChipCoordinate]:
        """The core of each of these tiles runs `code` once; `code` must be position-independent. Returns the tiles
        where it finished within `timeout` seconds."""
        if not locations:
            return []
        done_address = self.next_program_address
        program = run_once_code(code, done_address)
        # One block stays unused after each program: a program in the block right after another's final loop did not run.
        self.next_program_address += round_up(4 + 4 * len(program), self.CODE_ALIGNMENT) + self.CODE_ALIGNMENT
        if self.next_program_address > self.l1_end:
            raise TTException("The dump's programs do not fit in L1.")
        done = self.noc_offset + done_address
        # On every helper's tile: when those are all the Tensix tiles, the write is one multicast.
        self.device.noc_write_to_locations(self.tiles, done, bytes(4) + code_bytes(program), safe_mode=False)
        self.debug.halt(locations, self.core)
        self.debug.continue_at(locations, self.core, done_address + 4)

        def has_finished(location: OnChipCoordinate) -> bool:
            return self.device.noc_read32(location, done, safe_mode=False) == DONE_MARKER

        wait_until(lambda: all(has_finished(location) for location in locations), timeout)
        return [location for location in locations if has_finished(location)]

    def _start_address(self, core: BabyRiscDebug) -> int:
        start = core.risc_info.l1.translate_to_noc_address(
            core.baby_risc_info.get_code_start_address(core.register_store)
        )
        assert start is not None
        return start
