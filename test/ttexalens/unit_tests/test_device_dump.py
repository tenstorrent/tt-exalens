# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
import os
import sqlite3
import tempfile
import unittest

from test.ttexalens.unit_tests.test_base import init_default_test_context, is_simulation
from ttexalens import Context, NocId, read_from_device, write_to_device
from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device_dump import CaptureStatus

# The block types whose tiles the dump reads.
DUMPED_BLOCK_TYPES = ["functional_workers", "eth", "dram", "arc"]


class TestDeviceDump(unittest.TestCase):
    context: Context  # TTExaLens context
    is_supported: bool  # The dump supports only a local Blackhole chip
    database: sqlite3.Connection  # The file of the one dump that every test reads
    tensix: OnChipCoordinate  # The Tensix tile whose L1 got a pattern before the dump
    l1_before_dump: bytes  # The first bytes of that tile's L1 before the dump

    @classmethod
    def setUpClass(cls):
        cls.context = init_default_test_context()
        device = cls.context.devices[0]
        cls.is_supported = (
            not os.getenv("TTEXALENS_TESTS_REMOTE") and device.is_blackhole() and not is_simulation(device)
        )
        if not cls.is_supported:
            return
        cls.tensix = device.get_block_locations("functional_workers")[0]
        # The pattern covers the part of L1 that the dump overwrites before it captures L1, and has to put back.
        write_to_device(cls.tensix, 0x700, bytes(range(256)) * 2, context=cls.context)
        cls.l1_before_dump = bytes(read_from_device(cls.tensix, 0, num_bytes=0x1000, context=cls.context))
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        # The dump halts cores and overwrites part of L1, so the device is reset for the tests that follow.
        cls.addClassCleanup(cls.reset_device)
        path = os.path.join(directory.name, "dump.sqlite")
        device.dump(path)
        cls.database = sqlite3.connect(path)
        cls.addClassCleanup(cls.database.close)

    @classmethod
    def reset_device(cls) -> None:
        cls.context.umd_api.warm_reset(NocId.NOC0)
        cls.context = init_default_test_context()

    def setUp(self):
        if not self.is_supported:
            self.skipTest("The dump supports only a local Blackhole chip.")

    def test_no_step_failed(self):
        self.assertEqual(self.database.execute("SELECT Step, Error FROM dump_errors").fetchall(), [])

    def test_l1_is_as_before_the_dump(self):
        ((status, data),) = self.database.execute(
            "SELECT Status, Data FROM dump_device_memory WHERE Location = ? AND Region = 'l1'",
            (self.tensix.to_user_str(),),
        ).fetchall()
        self.assertEqual(status, CaptureStatus.CAPTURED.value)
        self.assertEqual(data[: len(self.l1_before_dump)], self.l1_before_dump)

    def test_every_block_is_listed(self):
        device = self.context.devices[0]
        blocks = [
            (location.to_user_str(), block_type)
            for block_type in device.block_types
            for location in device.get_block_locations(block_type)
        ]
        listed = self.database.execute("SELECT Location, BlockType FROM dump_blocks").fetchall()
        self.assertEqual(sorted(listed), sorted(blocks))

    def test_every_region_is_present(self):
        """Every region of the NoC memory map of every tile has a row, and with all its bytes if it is safe to read."""
        device = self.context.devices[0]
        for block_type in DUMPED_BLOCK_TYPES:
            for location in device.get_block_locations(block_type):
                where = location.to_user_str()
                rows = self.database.execute(
                    "SELECT Region, Address, Size, Status, LENGTH(Data) FROM dump_device_memory "
                    "WHERE Location = ? AND RISC IS NULL ORDER BY Region",
                    (where,),
                ).fetchall()
                regions = sorted(device.get_block(location).noc_memory_map.blocks, key=lambda region: region.name)
                self.assertEqual([row[0] for row in rows], [region.name for region in regions], where)
                for (name, address, size, status, data_size), region in zip(rows, regions):
                    with self.subTest(location=where, region=name):
                        self.assertEqual(address, region.memory_block.address.noc_address)
                        self.assertEqual(size, region.memory_block.size)
                        # A DRAM bank is 4 GiB, which the dump leaves out.
                        if name == "dram_bank":
                            self.assertEqual(status, CaptureStatus.LEFT_OUT.value)
                        elif region.is_safe_to_read(address, size) and region.is_accessible:
                            self.assertEqual(status, CaptureStatus.CAPTURED.value)
                        self.assertEqual(data_size, size if status == CaptureStatus.CAPTURED.value else None)

    def test_debug_bus_is_sampled(self):
        """Every Tensix tile has a sample of 16 bytes of every signal group of its debug bus."""
        device = self.context.devices[0]
        bus = device.get_block(self.tensix).debug_bus
        assert bus is not None
        expected = [(group, CaptureStatus.CAPTURED.value, 16) for group in sorted(bus.group_map)]
        for location in device.get_block_locations("functional_workers"):
            where = location.to_user_str()
            rows = self.database.execute(
                "SELECT SignalGroup, Status, LENGTH(Data) FROM dump_debug_bus WHERE Location = ? ORDER BY SignalGroup",
                (where,),
            ).fetchall()
            self.assertEqual(rows, expected, where)

    def test_every_core_is_present(self):
        """Every core of every tile has a row for its private memory, and its registers if its state was captured."""
        device = self.context.devices[0]
        for block_type in DUMPED_BLOCK_TYPES:
            for location in device.get_block_locations(block_type):
                where = location.to_user_str()
                rows = self.database.execute(
                    "SELECT RISC, Size, Status, LENGTH(Data) FROM dump_device_memory "
                    "WHERE Location = ? AND Region = 'data_private_memory' ORDER BY RISC",
                    (where,),
                ).fetchall()
                self.assertEqual([row[0] for row in rows], sorted(device.get_block(location).risc_names), where)
                for name, size, status, data_size in rows:
                    with self.subTest(location=where, core=name):
                        self.assertEqual(data_size, size if status == CaptureStatus.CAPTURED.value else None)
                        if status == CaptureStatus.CAPTURED.value:
                            registers = self.database.execute(
                                "SELECT Register FROM dump_risc_registers WHERE Location = ? AND RISC = ?",
                                (where, name),
                            ).fetchall()
                            expected = ["pc"] + [f"x{index}" for index in range(32)]
                            self.assertLessEqual(set(expected), {register for (register,) in registers})
