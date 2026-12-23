# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from abc import abstractmethod
from dataclasses import dataclass
import time
from typing import TYPE_CHECKING, Callable

from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device_dump.core_state_capture import CoreStateCapture, block_cores
from ttexalens.device_dump.debug_bus_samples import DebugBusSamples
from ttexalens.device_dump.dump import CaptureStatus, DumpFile
from ttexalens.device_dump.helper_cores import HelperCores
from ttexalens.device_dump.multi_tile_core_debug import MultiTileCoreDebug
from ttexalens.device_dump.niu_requests import NiuRequests
from ttexalens.device_dump.riscv_programs import PROGRAM_TIMEOUT, Copy, StoreStateProgram, copy_registers_code
from ttexalens.device_dump.utils import AddressRange, noc_address, round_up
from ttexalens.exceptions import HardwareError, TTException
from ttexalens.hardware.noc_block import NocBlock
from ttexalens.memory_map import MemoryMapBlockInfo

if TYPE_CHECKING:
    from ttexalens.device import Device

# The regions that are memory, which the dump reads in bulk; every other region is read 4 bytes per access.
MEMORY_REGIONS = ["l1", "arc_csm"]
# Seconds a core gets to read another tile.
READ_TIMEOUT = 1.0


@dataclass
class TensixL1Layout:
    """The L1 of a Tensix tile that the dump overwrites: the variables of the state programs from
    `variables_address` on, the scratch that the helper core fills from `scratch_address` up to
    `programs_address`, then the state programs and, after them, the helper core's programs. The core and the NoC
    see a Tensix tile's L1 at the same address; the steps rely on that."""

    variables_address: int
    scratch_address: int
    programs_address: int


@dataclass
class ScratchRegion:
    """A region of a tile, and the L1 address where it goes in a tile's scratch."""

    region: MemoryMapBlockInfo
    address: int


@dataclass
class ScratchLayout:
    """Where regions go in a tile's scratch. The tile sends `size` bytes of scratch for them."""

    regions: list[ScratchRegion]
    size: int


class DeviceDumper:
    """The ways a dump reads a chip that has Tensix tiles with NIUs and baby RISC cores with debug hardware. `run`
    creates the file, `dump`, and calls run_steps, in which the chip runs the steps in its own order: see
    blackhole/dumper.py. Each step reads one kind of content in one way and adds its rows to the file.

    The Tensix tiles do the work, so that the host reads and writes little itself. Every core stores its own state
    (CoreStateCapture), and one core per Tensix tile, the one named `helper_core_name`, then runs other code
    (HelperCores): it copies the tile's registers, and it reads the tiles of other types. `layout` says where all
    that goes in a Tensix tile's L1, and the tile's NIU sends L1 to the host (`niu`). The dump's programs overwrite
    L1 only on the tiles whose L1 reached the host: `tiles_with_captured_l1`.

    Each Tensix tile's debug hardware also writes samples of the tile's debug bus into the scratch
    (DebugBusSamples)."""

    def __init__(
        self,
        device: Device,
        niu: NiuRequests,
        csrs: dict[str, int],
        interrupted_pc_csr: str,
        csrs_reset_by_flush: list[str],
        helper_core_name: str,
        layout: TensixL1Layout,
    ):
        """`csrs` are the CSRs that every core stores, each name with its number. `interrupted_pc_csr` names the one
        that holds the pc of a core that an interrupt sent to its program, `csrs_reset_by_flush` those that the debug
        hardware resets when it sends a halted core to its program."""
        self.device = device
        self.niu = niu
        self.csrs = csrs
        self.interrupted_pc_csr = interrupted_pc_csr
        self.csrs_reset_by_flush = csrs_reset_by_flush
        self.layout = layout
        self.tensix_locations = device.get_block_locations("functional_workers")
        self.tensix_block = device.get_block(self.tensix_locations[0])
        self.tensix_core_capture = CoreStateCapture(
            device,
            self.tensix_locations,
            self.tensix_block.risc_names,
            csrs,
            layout.variables_address,
            layout.programs_address,
            niu.send_memory,
        )
        self.helpers = HelperCores(
            device,
            self.tensix_core_capture.cores_by_name[helper_core_name],
            layout.programs_address + self.tensix_core_capture.programs_size,
        )
        # At the start of the scratch: the samples are sent before the helper core uses it.
        self.debug_bus_samples = DebugBusSamples(device, self.tensix_block, layout.scratch_address)
        self.tiles_with_captured_l1: set[OnChipCoordinate] = set()
        self.device_failed = False
        # Created by run once the checks that can refuse a dump have passed, so that a refused dump leaves no file.
        self.dump: DumpFile

    def run(self, path: str) -> None:
        """Dumps the chip into a new SQLite file at `path`."""
        started = time.monotonic()
        context = self.device._context
        noc_failover = context.noc_failover
        # A dump stays on one NOC, because its tiles send through that NOC's NIU.
        context.noc_failover = False
        try:
            self.check_can_dump()
            l1 = self.tensix_block.noc_memory_map.find_by_name("l1")
            assert l1 is not None
            self.niu.reserve_host_buffer(len(self.tensix_locations) * l1.memory_block.size)
            self.dump = DumpFile(self.device, path)
            self.run_steps()
        finally:
            context.noc_failover = noc_failover
        self.dump.finish(started)

    @abstractmethod
    def check_can_dump(self) -> None:
        """Raises if reading the chip could stall the host. Runs before the file is created."""
        pass

    @abstractmethod
    def run_steps(self) -> None:
        """Runs the steps, each through `attempt`, in the chip's order."""
        pass

    def attempt(self, name: str, step: Callable[[], None]) -> None:
        """Runs one step. The dump is best effort: a step that fails is recorded under `name` and the next step
        runs with what there is. After a HardwareError the device must not be used, so no later step runs."""
        if self.device_failed:
            return
        try:
            step()
        except (Exception, HardwareError) as error:
            self.device_failed = isinstance(error, HardwareError)
            self.dump.add_failed_step(name, f"{type(error).__name__}: {error}")

    def keep_what_the_dump_changes(self, also_changed: list[AddressRange]) -> None:
        """Reads on every Tensix tile, before the dump changes them, the NIU request registers, the debug
        hardware's registers, the state programs' L1, the helper core's reset and `also_changed`. They go back into
        the bytes that a later step captures of their region."""
        changed = (
            self.niu.changed_addresses()
            + self.debug_bus_samples.changed_addresses()
            + MultiTileCoreDebug.changed_addresses(self.helpers.core)
            + self.tensix_core_capture.changed_addresses()
            + self.helpers.changed_addresses()
            + also_changed
        )
        for address_range in changed:
            region = self.tensix_block.noc_memory_map.find_by_noc_address(address_range.address)
            assert region is not None
            is_memory = region.name in MEMORY_REGIONS
            offset = address_range.address - noc_address(region)
            for location in self.tensix_locations:
                data = self._read(location, address_range.address, address_range.size, register_access=not is_memory)
                self.dump.keep_original_bytes(location, region, offset, bytes(data))

    def capture_tensix_l1(self) -> None:
        """Each Tensix tile's NIU sends the tile's L1 to the host."""
        l1 = self.tensix_block.noc_memory_map.find_by_name("l1")
        assert l1 is not None
        memory = self.niu.send_memory(self.tensix_locations, noc_address(l1), l1.memory_block.size)
        for location, data in zip(self.tensix_locations, memory):
            if isinstance(data, memoryview):
                self.tiles_with_captured_l1.add(location)
            self.dump.add_region(location, l1, data)

    def capture_tensix_debug_bus(self) -> None:
        """Each Tensix tile's debug hardware writes a sample of every signal group of the debug bus into the
        scratch, and the tile sends it to the host. Tiles whose L1 did not reach the host are left alone. The cores
        must be stopped and not yet in their state program, so that the samples show them as they stopped."""
        samples = self.debug_bus_samples
        tiles = [location for location in self.tensix_locations if location in self.tiles_with_captured_l1]
        samples.take(tiles)
        scratch: dict[OnChipCoordinate, memoryview | CaptureStatus] = {}
        if tiles:
            sent = self.niu.send_memory(tiles, samples.noc_address, round_up(samples.size, self.niu.SEND_ALIGNMENT))
            scratch = dict(zip(tiles, sent))
        for location in self.tensix_locations:
            data = scratch.get(location, CaptureStatus.TILE_L1_NOT_CAPTURED)
            if isinstance(data, CaptureStatus):
                self.dump.add_debug_bus_samples(location, [(group, data) for group in samples.groups])
            else:
                self.dump.add_debug_bus_samples(
                    location,
                    [
                        (group, CaptureStatus.TIMED_OUT if sample is None else sample)
                        for group, sample in samples.samples_in(data)
                    ],
                )

    def capture_tensix_cores(self) -> None:
        """Every Tensix core stores its own state, where the tile's L1 reached the host. The cores must have been
        stopped: see blackhole/dumper.py."""
        self.tensix_core_capture.skip_tiles_without_captured_l1(self.tiles_with_captured_l1)
        self.tensix_core_capture.capture(self.interrupted_pc_csr, self.csrs_reset_by_flush)
        for tile_core in self.tensix_core_capture.tile_cores:
            self.dump.add_core(tile_core)

    def capture_tensix_registers(self, also_read: list[str]) -> None:
        """The helper core of each Tensix tile copies the tile's registers into the scratch, and the tile sends the
        scratch to the host. The host itself reads the registers of a tile whose copy did not reach it. `also_read`
        names regions to read although they are marked unsafe to read."""
        regions = [
            region
            for region in self._add_skipped_regions(self.tensix_block, self.tensix_locations, also_read, [])
            if region.name not in MEMORY_REGIONS
        ]
        layout = self._scratch_layout(regions)
        copies: list[Copy] = []
        for scratch_region in layout.regions:
            source = scratch_region.region.memory_block.address.private_address
            assert source is not None
            copies.append(Copy(source, scratch_region.address, scratch_region.region.memory_block.size))
        copied = self.helpers.run(copy_registers_code(copies), self.helpers.tiles, PROGRAM_TIMEOUT)
        scratch = self._send_scratch(copied, layout)
        for location in self.tensix_locations:
            data = scratch.get(location)
            if isinstance(data, memoryview):
                self._add_copied_regions(location, layout, data)
            else:
                self._read_regions(location, regions)

    def capture_core_regions(self, core_name: str, names: list[str]) -> None:
        """The core `core_name` of each Tensix tile copies the regions named in `names`, which only a core reaches,
        from its own memory map into the scratch, and the tile sends the scratch to the host. The helper core does
        it on every tile where it runs, another core where it stored its state."""
        helpers = self.helpers
        if core_name != helpers.core.risc_info.risc_name:
            cores = self.tensix_core_capture.cores_by_name[core_name]
            helpers = HelperCores(self.device, cores, self.helpers.next_program_address)
        layout = ScratchLayout([], 0)
        copies: list[Copy] = []
        for region in helpers.core.risc_info.memory_map.blocks:
            if region.name not in names:
                continue
            source = region.memory_block.address.private_address
            assert source is not None
            address = self.layout.scratch_address + layout.size
            layout.regions.append(ScratchRegion(region, address))
            copies.append(Copy(source, address, region.memory_block.size))
            layout.size += round_up(region.memory_block.size, self.niu.SEND_ALIGNMENT)
        tiles = helpers.tiles
        scratch = self._send_scratch(helpers.run(copy_registers_code(copies), tiles, PROGRAM_TIMEOUT), layout)
        # The helper core's next program goes after the other core's.
        self.helpers.next_program_address = helpers.next_program_address
        for tile_core in helpers.cores:
            location = tile_core.risc_debug.location
            status = CaptureStatus.TIMED_OUT if location in tiles else tile_core.status
            assert status is not None
            data = scratch.get(location, status)
            for scratch_region in layout.regions:
                start = scratch_region.address - self.layout.scratch_address
                end = start + scratch_region.region.memory_block.size
                captured: memoryview | CaptureStatus = data if isinstance(data, CaptureStatus) else data[start:end]
                self.dump.add_core_region(tile_core.risc_debug, scratch_region.region, captured)

    def capture_tiles_by_readers(self, block_type: str, leave_out: list[str]) -> None:
        """Tensix tiles read the L1 and registers of the tiles of another type into their scratch, one reader per
        tile, and send it to the host. The reader's helper core issues the reads, so a read that is never answered
        stalls no host CPU: the host reads none of these tiles itself, also when no Tensix tile has a helper core
        to do it. The regions named in `leave_out` are not read."""
        locations = self.device.get_block_locations(block_type)
        if not locations:
            return
        regions = self._add_skipped_regions(self.device.get_block(locations[0]), locations, [], leave_out)
        layout = self._scratch_layout(regions)
        helper_tiles = self.helpers.tiles
        if not helper_tiles:
            for location in locations:
                self._add_copied_regions(location, layout, CaptureStatus.NO_READER)
            return
        memory: list[Copy] = []
        registers: list[Copy] = []
        for scratch_region in layout.regions:
            region = scratch_region.region
            copy = Copy(noc_address(region), scratch_region.address, region.memory_block.size)
            if region.name in MEMORY_REGIONS:
                memory.append(copy)
            else:
                registers.append(copy)
        code = self.niu.read_tile_code(memory, registers)
        for first in range(0, len(locations), len(helper_tiles)):
            targets = locations[first : first + len(helper_tiles)]
            readers = helper_tiles[: len(targets)]
            self.niu.aim_readers(readers, targets)
            finished = self.helpers.run(code, readers, READ_TIMEOUT)
            scratch = self._send_scratch(finished, layout)
            for target, reader in zip(targets, readers):
                data = scratch.get(reader, CaptureStatus.TIMED_OUT)
                if isinstance(data, memoryview):
                    self.tiles_with_captured_l1.add(target)
                self._add_copied_regions(target, layout, data)

    def capture_cores(self, block_type: str) -> None:
        """The cores of the tiles of one type store their own state like the Tensix cores, and the host reads it:
        firmware uses these tiles' NIUs, so the tiles are not made to send anything themselves. Tiles whose L1 did
        not reach the host are left alone. The variables are at the same address as on a Tensix tile, and each
        core's program goes to the end of its tile's L1, one core after another: two programs would reach down to
        what firmware keeps below them, such as an Ethernet tile's boot results at 0x7CC00, which tt-umd reads when
        it opens the device."""
        locations = self.device.get_block_locations(block_type)
        if not locations:
            return
        captures: list[CoreStateCapture] = []
        for core in block_cores(self.device.get_block(locations[0])):
            l1 = core.risc_info.l1
            assert l1.address.private_address is not None
            end_of_l1 = l1.address.private_address + l1.size
            captures.append(
                CoreStateCapture(
                    self.device,
                    locations,
                    [core.risc_info.risc_name],
                    self.csrs,
                    self.layout.variables_address,
                    end_of_l1 - StoreStateProgram.size(core),
                    self._read_by_host,
                )
            )
        # Every core of a tile is halted before the first program overwrites part of the tile's L1.
        for capture in captures:
            capture.skip_tiles_without_captured_l1(self.tiles_with_captured_l1)
            capture.halt()
        for capture in captures:
            capture.load_programs()
            capture.capture(self.interrupted_pc_csr, self.csrs_reset_by_flush)
            for tile_core in capture.tile_cores:
                self.dump.add_core(tile_core)

    def capture_block_by_host(self, block: NocBlock) -> None:
        """The host reads the block's regions itself."""
        self._read_regions(block.location, self._add_skipped_regions(block, [block.location], [], []))

    def _read_regions(self, location: OnChipCoordinate, regions: list[MemoryMapBlockInfo]) -> None:
        for region in regions:
            is_memory = region.name in MEMORY_REGIONS
            data = self._read(location, noc_address(region), region.memory_block.size, register_access=not is_memory)
            self.dump.add_region(location, region, data)

    def _read(self, location: OnChipCoordinate, address: int, size: int, register_access: bool) -> bytearray:
        data = bytearray(size)
        self.device.noc_read(location, address, data, safe_mode=False, register_access=register_access)
        return data

    def _read_by_host(
        self, locations: list[OnChipCoordinate], address: int, size: int
    ) -> list[memoryview | CaptureStatus]:
        return [memoryview(self._read(location, address, size, register_access=False)) for location in locations]

    def _scratch_layout(self, regions: list[MemoryMapBlockInfo]) -> ScratchLayout:
        alignment = self.niu.SEND_ALIGNMENT
        scratch_regions: list[ScratchRegion] = []
        offset = 0
        for region in regions:
            # What a tile reads from another tile goes to an address that equals its source modulo the alignment.
            offset = round_up(offset, alignment) + noc_address(region) % alignment
            scratch_regions.append(ScratchRegion(region, self.layout.scratch_address + offset))
            offset += region.memory_block.size
        return ScratchLayout(scratch_regions, round_up(offset, alignment))

    def _send_scratch(
        self, senders: list[OnChipCoordinate], layout: ScratchLayout
    ) -> dict[OnChipCoordinate, memoryview | CaptureStatus]:
        scratch_size = self.layout.programs_address - self.layout.scratch_address
        if layout.size > scratch_size:
            raise TTException(f"The dump needs {layout.size} bytes of scratch in L1 and has {scratch_size}.")
        if not senders:
            return {}
        return dict(zip(senders, self.niu.send_memory(senders, self.layout.scratch_address, layout.size)))

    def _add_skipped_regions(
        self, block: NocBlock, locations: list[OnChipCoordinate], also_read: list[str], leave_out: list[str]
    ) -> list[MemoryMapBlockInfo]:
        """Adds the rows of the regions that are not read, on each location: UNSAFE for the regions that are not
        safe to read, unless named in `also_read`, then LEFT_OUT for those named in `leave_out`. Returns the other
        regions of the block type, which are to be read."""
        regions: list[MemoryMapBlockInfo] = []
        left_out: list[MemoryMapBlockInfo] = []
        for region in block.noc_memory_map.blocks:
            is_safe = region.is_safe_to_read(noc_address(region), region.memory_block.size) and region.is_accessible
            if not is_safe and region.name not in also_read:
                for location in locations:
                    self.dump.add_region(location, region, CaptureStatus.UNSAFE)
            elif region.name in leave_out:
                left_out.append(region)
            else:
                regions.append(region)
        for region in left_out:
            for location in locations:
                self.dump.add_region(location, region, CaptureStatus.LEFT_OUT)
        return regions

    def _add_copied_regions(
        self, location: OnChipCoordinate, layout: ScratchLayout, data: memoryview | CaptureStatus
    ) -> None:
        """Adds the regions of `layout`: from `data`, a tile's scratch, or with the status that says why there is
        none."""
        for scratch_region in layout.regions:
            region = scratch_region.region
            if isinstance(data, CaptureStatus):
                self.dump.add_region(location, region, data)
            else:
                start = scratch_region.address - self.layout.scratch_address
                self.dump.add_region(location, region, data[start : start + region.memory_block.size])
