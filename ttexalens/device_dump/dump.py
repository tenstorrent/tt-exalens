# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import sqlite3
import time
from typing import TYPE_CHECKING, Iterable

from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device_dump.utils import noc_address
from ttexalens.memory_map import MemoryMapBlockInfo

if TYPE_CHECKING:
    from ttexalens.device import Device
    from ttexalens.device_dump.core_state_capture import TileCore
    from ttexalens.device_dump.debug_bus_samples import SampledGroup
    from ttexalens.hardware.baby_risc_debug import BabyRiscDebug


# Version of the tables that DumpFile writes.
SCHEMA_VERSION = 1


class CaptureStatus(Enum):
    CAPTURED = "captured"
    NOT_CAPTURED = "not captured"  # Of a block: none of its regions is captured.
    UNSAFE = "marked unsafe"  # The memory map marks the region unsafe to read.
    LEFT_OUT = "left out"  # The dump does not read this region on this chip.
    CORE_IN_RESET = "core in reset"
    NIU_BUSY = "NIU busy"  # The tile's NIU was busy with another request.
    TIMED_OUT = "timed out"  # The bytes or the sample did not arrive, or the core's program did not finish, in time.
    NO_READER = "no reader"  # No Tensix tile had a core that could read this tile.
    NOT_HALTED = "not halted"
    INTERRUPT_NOT_TAKEN = "interrupt not taken"
    TILE_L1_NOT_CAPTURED = "tile's L1 not captured"  # The tile was left alone: its L1 did not reach the host.


@dataclass
class OriginalBytes:
    region_name: str
    offset: int
    data: bytes


class DumpFile:
    """The dump of one device: an SQLite file that is written while the device is read. A row goes to the file when
    it is added, so the dump is never held in memory, and `finish` commits the rows once all of them are added.
    Each row takes its name, address and size from the memory maps, and gets back the bytes that the dump itself
    changed before it read them."""

    def __init__(self, device: Device, path: str):
        """Creates the file at `path`."""
        self.device = device
        self.original: dict[OnChipCoordinate, list[OriginalBytes]] = {}
        self.captured_locations: set[OnChipCoordinate] = set()
        self.database = sqlite3.connect(path)
        # With 64 KiB pages the file is written about a quarter faster than with SQLite's default of 4 KiB.
        self.database.execute("PRAGMA page_size=65536")
        # Waiting until the disk holds the file would add a third of a second to the dump.
        self.database.execute("PRAGMA synchronous=OFF")
        self.database.execute(
            "CREATE TABLE dump_devices (Device INTEGER, UniqueId TEXT, Arch TEXT, BoardType TEXT, "
            "FirmwareVersion TEXT, ClusterDescriptor TEXT, CapturedAt TEXT, DurationSeconds REAL, "
            "SchemaVersion INTEGER)"
        )
        self.database.execute("CREATE TABLE dump_blocks (Device INTEGER, Location TEXT, BlockType TEXT, Status TEXT)")
        self.database.execute(
            "CREATE TABLE dump_device_memory (Device INTEGER, Location TEXT, RISC TEXT, Region TEXT, "
            "Address INTEGER, Size INTEGER, Status TEXT, Data BLOB)"
        )
        self.database.execute(
            "CREATE TABLE dump_risc_registers (Device INTEGER, Location TEXT, RISC TEXT, Register TEXT, Value INTEGER)"
        )
        self.database.execute(
            "CREATE TABLE dump_debug_bus (Device INTEGER, Location TEXT, SignalGroup TEXT, DaisySel INTEGER, "
            "SignalSel INTEGER, Status TEXT, Data BLOB)"
        )
        self.database.execute("CREATE TABLE dump_errors (Device INTEGER, Step TEXT, Error TEXT)")
        self.database.execute(
            "INSERT INTO dump_devices VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?)",
            (
                device.id,
                f"{device.unique_id:#x}",
                str(device._arch),
                str(device.board_type),
                str(device.firmware_version),
                device._context.file_api.get_file(device._context.cluster_descriptor.serialize_to_file()),
                datetime.now().isoformat(),
                SCHEMA_VERSION,
            ),
        )
        self.database.commit()

    def keep_original_bytes(
        self, location: OnChipCoordinate, region: MemoryMapBlockInfo, offset: int, data: bytes
    ) -> None:
        """Takes what `region` held at `offset` before the dump changed it. add_region puts it back."""
        if location not in self.original:
            self.original[location] = []
        self.original[location].append(OriginalBytes(region.name, offset, data))

    def add_region(
        self, location: OnChipCoordinate, region: MemoryMapBlockInfo, data: bytearray | memoryview | CaptureStatus
    ) -> None:
        """Adds a region of a block: `data` is its bytes, or why it has none. The original bytes kept for it are
        put back into its bytes."""
        if isinstance(data, CaptureStatus):
            status, captured = data, None
        else:
            status, captured = CaptureStatus.CAPTURED, data
            self.captured_locations.add(location)
            for original in self.original.get(location, []):
                if original.region_name == region.name:
                    data[original.offset : original.offset + len(original.data)] = original.data
        self.database.execute(
            "INSERT INTO dump_device_memory VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                self.device.id,
                location.to_user_str(),
                None,
                region.name,
                noc_address(region),
                region.memory_block.size,
                status.value,
                captured,
            ),
        )

    def add_core_region(
        self, core: BabyRiscDebug, region: MemoryMapBlockInfo, data: bytearray | memoryview | CaptureStatus
    ) -> None:
        """Adds a region that only a core reaches, at the address where `core` sees it: `data` is its bytes, or why
        it has none."""
        status, captured = (data, None) if isinstance(data, CaptureStatus) else (CaptureStatus.CAPTURED, data)
        self.database.execute(
            "INSERT INTO dump_device_memory VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                self.device.id,
                core.location.to_user_str(),
                core.risc_info.risc_name,
                region.name,
                region.memory_block.address.private_address,
                region.memory_block.size,
                status.value,
                captured,
            ),
        )

    def add_core(self, tile_core: TileCore) -> None:
        """Adds the registers and the private memory of one core of one tile. Its `status`, which must be set, is
        that of the private memory."""
        assert tile_core.status is not None
        core = tile_core.risc_debug
        private_memory = core.baby_risc_info.data_private_memory
        assert private_memory is not None and private_memory.address.private_address is not None
        where = core.location.to_user_str()
        name = core.risc_info.risc_name
        if tile_core.status == CaptureStatus.CAPTURED:
            self.captured_locations.add(core.location)
        self.database.executemany(
            "INSERT INTO dump_risc_registers VALUES (?, ?, ?, ?, ?)",
            [(self.device.id, where, name, register, value) for register, value in tile_core.registers.items()],
        )
        self.database.execute(
            "INSERT INTO dump_device_memory VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                self.device.id,
                where,
                name,
                "data_private_memory",
                private_memory.address.private_address,
                private_memory.size,
                tile_core.status.value,
                tile_core.private_memory,
            ),
        )

    def add_debug_bus_samples(
        self, location: OnChipCoordinate, samples: Iterable[tuple[SampledGroup, bytes | CaptureStatus]]
    ) -> None:
        """Adds one tile's debug bus samples: for each signal group its 16 bytes, the group's 128 bits with bit 0
        first, or why it has none."""
        where = location.to_user_str()
        rows = []
        for group, sample in samples:
            status, data = (sample, None) if isinstance(sample, CaptureStatus) else (CaptureStatus.CAPTURED, sample)
            rows.append((self.device.id, where, group.name, group.daisy_sel, group.sig_sel, status.value, data))
        self.database.executemany("INSERT INTO dump_debug_bus VALUES (?, ?, ?, ?, ?, ?, ?)", rows)

    def add_failed_step(self, step: str, error: str) -> None:
        """Adds a step of the dump that failed. What the step would have captured is missing or incomplete."""
        self.database.execute("INSERT INTO dump_errors VALUES (?, ?, ?)", (self.device.id, step, error))

    def finish(self, started: float) -> None:
        """Adds the blocks, commits every row, records the time the dump took since `started`, a time.monotonic()
        value, and closes the file. A block is captured if any of its regions is."""
        for block_type in self.device.block_types:
            for location in self.device.get_block_locations(block_type):
                captured = location in self.captured_locations
                status = CaptureStatus.CAPTURED if captured else CaptureStatus.NOT_CAPTURED
                self.database.execute(
                    "INSERT INTO dump_blocks VALUES (?, ?, ?, ?)",
                    (self.device.id, location.to_user_str(), block_type, status.value),
                )
        self.database.commit()
        self.database.execute("UPDATE dump_devices SET DurationSeconds = ?", (time.monotonic() - started,))
        self.database.commit()
        self.database.close()
