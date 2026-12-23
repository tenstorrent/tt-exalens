# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
import unittest
from unittest.mock import Mock, patch
from parameterized import parameterized
from ttexalens.context import Context, NocId
from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device import Device
from ttexalens.exceptions import UnsafeAccessException
from ttexalens.hardware.quasar.device import QuasarDevice
from ttexalens.hardware.quasar.functional_overlay_registers import register_map as overlay_register_map
from ttexalens.hardware.quasar.functional_worker_block import QuasarFunctionalWorkerBlock
from ttexalens.hardware.quasar.niu_registers import niu_register_map
from ttexalens.hardware.quasar.tensix_niu_registers import tensix_niu_register_map

# Tensix tile at NOC0 (0, 1), as in a Quasar 1x3 model. NOC_NODE_ID has x in bits 5:0 and y in bits 11:6.
WORKER_NOC0 = (0, 1)
NODE_ID_VALUE = (WORKER_NOC0[1] << 6) | WORKER_NOC0[0]


class TestQuasarWorkerNiuRegisters(unittest.TestCase):
    """NIU registers of a Quasar Tensix tile, read through QuasarDevice with UMD mocked and safe mode on."""

    block: QuasarFunctionalWorkerBlock

    def setUp(self):
        context = Mock(spec=Context)
        context.noc_id = NocId.NOC0
        context.noc_failover = False
        context.safe_mode = True
        context.dma_read_threshold = 24
        context.dma_write_threshold = 56
        self.umd_device = Mock()
        self.umd_device.noc_read.side_effect = self.umd_noc_read
        with patch.object(Device, "_init_coordinate_systems"):
            self.device = QuasarDevice(0, self.umd_device, context)
        self.device._noc0_to_block_type = {WORKER_NOC0: "functional_workers"}
        self.device._from_noc0 = {(WORKER_NOC0, "logical"): ((0, 0), "functional_workers")}
        self.location = OnChipCoordinate(*WORKER_NOC0, "noc0", self.device)
        block = self.location.noc_block
        assert isinstance(block, QuasarFunctionalWorkerBlock)
        self.block = block

    @staticmethod
    def umd_noc_read(noc_id, noc_x, noc_y, address, buffer, *args, **kwargs):
        buffer[:4] = NODE_ID_VALUE.to_bytes(4, "little")

    def read(self, noc_id: NocId, register_name: str) -> tuple[int, NocId, bool]:
        """Reads the register through the store of noc_id. Returns address, NOC and register_access of UMD's read."""
        self.umd_device.noc_read.reset_mock()
        self.block.get_register_store(noc_id).read_register(register_name)
        read_noc_id, noc_x, noc_y, address = self.umd_device.noc_read.call_args.args[:4]
        self.assertEqual((noc_x, noc_y), WORKER_NOC0)
        return address, read_noc_id, self.umd_device.noc_read.call_args.kwargs["register_access"]

    def test_noc_node_id(self):
        """tt-triage's check_noc_locations: NOC_NODE_ID of the worker, through NOC0."""
        self.assertEqual(self.block.get_register_store(NocId.NOC0).read_register("NOC_NODE_ID"), NODE_ID_VALUE)
        self.assertEqual(self.read(NocId.NOC0, "NOC_NODE_ID"), (0x02000064, NocId.NOC0, True))

    @parameterized.expand([(0,), (1,), (2,), (3,)])
    def test_command_buffer_cmd_ctrl(self, command_buffer: int):
        """tt-triage's check_cb_inactive: NOC_CMD_CTRL of each command buffer."""
        address, _, _ = self.read(NocId.NOC0, f"NOC_CMD_CTRL_CB{command_buffer}")
        self.assertEqual(address, 0x02000060 + command_buffer * 0x800)

    @parameterized.expand(
        [
            # Addresses from tt-metal's tt_metal/hw/inc/internal/tt-2xx/quasar/noc/noc_parameters.h
            ("NOC_CTRL_LO_CB1", 0x02000818),
            ("NOC_AT_LEN_CB2", 0x02001028),
            ("NOC_ENDPOINT_ID_CB3", 0x02001868),
            ("NOC_CLEAR_OUTSTANDING_REQ_CNT", 0x0200007C),
            ("NIU_CFG_0", 0x02000100),
            ("NIU_TRANS_COUNT_RTZ_CLR", 0x02000124),
            ("NIU_MST_RD_RESP_RECEIVED", 0x02000208),
            ("NIU_SLV_POSTED_WR_REQ_STARTED", 0x020002F4),
            ("NOC_SEC_FENCE_FIFO_RDDATA", 0x020004A8),
            ("PORT1_OUT_FLIT_COUNTER", 0x02000600),
            ("PORT4_IN_FLIT_COUNTER", 0x020007C0),
        ]
    )
    def test_register_address(self, register_name: str, address: int):
        self.assertEqual(self.read(NocId.NOC0, register_name)[0], address)

    def test_niu_registers_are_read_only_in_safe_mode(self):
        """Writing NOC_CMD_CTRL starts a NOC transaction, so safe mode must not allow it."""
        with self.assertRaises(UnsafeAccessException):
            self.block.get_register_store(NocId.NOC0).write_register("NOC_CMD_CTRL_CB0", 1)
        self.umd_device.noc_write.assert_not_called()

    def test_overlay_registers_unchanged_with_noc0(self):
        """read_register and the reg command always pass a NOC, so the store of NOC0 keeps the overlay registers."""
        overlay_store = self.block.overlay.register_store
        store = self.block.get_register_store(NocId.NOC0)
        for register_name in overlay_store.get_register_names():
            self.assertEqual(
                store.get_register_description(register_name), overlay_store.get_register_description(register_name)
            )

    def test_store_without_noc_and_neo_is_overlay(self):
        """Rocket core debug and dump-overlay-state ask for a store without NOC and NEO."""
        self.assertIs(self.block.get_register_store(), self.block.overlay.register_store)

    @parameterized.expand([(None,), (NocId.NOC0,)])
    def test_neo_store(self, noc_id: NocId | None):
        for neo in self.block.neos:
            self.assertIs(self.block.get_register_store(noc_id, neo.neo_id), neo.register_store)

    def test_niu_and_overlay_register_names_differ(self):
        """The store of NOC0 has both maps, so a shared name would hide one of the registers."""
        self.assertEqual(set(tensix_niu_register_map) & set(overlay_register_map), set())

    def test_other_tiles_keep_their_niu_layout(self):
        """Only a Tensix tile's NIU moved the command buffer registers: the NOC2AXI NIU of other tiles keeps
        NOC_CMD_CTRL at 0x40 and NOC_NODE_ID at 0x44, as in tt-metal's quasar/noc/registers/noc2axi_reg.h."""
        self.assertEqual(niu_register_map["NOC_CMD_CTRL_CB0"].offset, 0x40)
        self.assertEqual(niu_register_map["NOC_NODE_ID"].offset, 0x44)


if __name__ == "__main__":
    unittest.main()
