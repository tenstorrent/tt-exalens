# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
import unittest
from unittest.mock import Mock, patch
from parameterized import parameterized
from ttexalens.cli_commands import noc as noc_command
from ttexalens.context import Context, NocId
from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device import Device
from ttexalens.exceptions import UnsafeAccessException
from ttexalens.hardware.quasar.device import QuasarDevice
from ttexalens.hardware.quasar.functional_overlay_registers import register_map as overlay_register_map
from ttexalens.hardware.quasar.functional_worker_block import QuasarFunctionalWorkerBlock
from ttexalens.hardware.quasar.niu_registers import niu_register_map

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

    @parameterized.expand([(NocId.NOC0,), (NocId.SYSTEM_NOC,)])
    def test_noc_node_id(self, noc_id: NocId):
        """tt-triage's check_noc_locations: NOC_NODE_ID of the worker, through the NOC the store is for."""
        self.assertEqual(self.block.get_register_store(noc_id).read_register("NOC_NODE_ID"), NODE_ID_VALUE)
        self.assertEqual(self.read(noc_id, "NOC_NODE_ID"), (0x02000064, noc_id, True))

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

    @parameterized.expand([(NocId.NOC0,), (NocId.SYSTEM_NOC,)])
    def test_overlay_registers_unchanged_with_noc(self, noc_id: NocId):
        """read_register and the reg command always pass a NOC, so the store of a NOC keeps the overlay registers."""
        overlay_store = self.block.overlay.register_store
        store = self.block.get_register_store(noc_id)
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

    def test_noc1_is_invalid(self):
        with self.assertRaises(ValueError):
            self.block.get_register_store(NocId.NOC1)

    def test_niu_and_overlay_register_names_differ(self):
        """The store of a NOC has both maps, so a shared name would hide one of the registers."""
        self.assertEqual(set(niu_register_map) & set(overlay_register_map), set())

    def run_noc_command(self, command: str) -> None:
        """Runs the noc command on the worker, the current device and location, as the CLI does."""
        ui_state = Mock()
        ui_state.current_device = self.device
        ui_state.current_location.change_device.return_value = self.location
        self.umd_device.noc_read.reset_mock()
        noc_command.run(command, Mock(spec=Context), ui_state)

    @parameterized.expand([("noc",), ("noc all",), ("noc register NOC_NODE_ID",)])
    def test_noc_command_reads_each_noc(self, command: str):
        """Without --noc, the noc command shows each NOC the device has: on Quasar NOC0 and SYSTEM_NOC, not NOC1."""
        self.run_noc_command(command)
        read_nocs = {call.args[0] for call in self.umd_device.noc_read.call_args_list}
        self.assertEqual(read_nocs, {NocId.NOC0, NocId.SYSTEM_NOC})

    @parameterized.expand([("noc status --noc 2",), ("noc status --noc system_noc",)])
    def test_noc_command_reads_system_noc(self, command: str):
        self.run_noc_command(command)
        read_nocs = {call.args[0] for call in self.umd_device.noc_read.call_args_list}
        self.assertEqual(read_nocs, {NocId.SYSTEM_NOC})

    @parameterized.expand(
        [
            ("noc", ["NOC0 Status Registers", "SYSTEM_NOC Status Registers"]),
            ("noc status", ["NOC0 Status Registers", "SYSTEM_NOC Status Registers"]),
            ("noc all", ["All NOC Registers"]),
        ]
    )
    def test_noc_command_runs_the_subcommand_given(self, command: str, headers: list[str]):
        """docopt took "status" and "all" for the value of --noc, so "noc all" printed the status registers."""
        with patch.object(noc_command.formatter, "print_header") as print_header:
            self.run_noc_command(command)
        self.assertEqual([call.args[0] for call in print_header.call_args_list], headers)

    def test_noc_all_shows_each_noc(self):
        """noc all shows a table for each NOC, titled with its name, of the NOC's registers read through it."""
        store = self.block.get_register_store(NocId.NOC0)
        niu_addresses = {store.get_register_description(name).noc_address for name in niu_register_map}
        with patch.object(noc_command, "display_grouped_data") as display_grouped_data:
            self.run_noc_command("noc all")
        tables = display_grouped_data.call_args.args[0]
        self.assertEqual(list(tables), ["NOC0 Registers", "SYSTEM_NOC Registers"])
        for rows in tables.values():
            self.assertEqual({name for name, _, _ in rows}, set(niu_register_map))
        reads = {(call.args[0], call.args[3]) for call in self.umd_device.noc_read.call_args_list}
        self.assertEqual(
            reads, {(noc_id, address) for noc_id in (NocId.NOC0, NocId.SYSTEM_NOC) for address in niu_addresses}
        )

    def test_noc_register_search_with_noc(self):
        """docopt took the value of --noc for the value of --max when --max was not given."""
        with patch.object(noc_command.util, "ERROR") as error:
            self.run_noc_command("noc register --search NOC_NODE_ID --noc 0")
        error.assert_not_called()
        reads = {(call.args[0], call.args[3]) for call in self.umd_device.noc_read.call_args_list}
        self.assertEqual(reads, {(NocId.NOC0, 0x02000064)})

    @parameterized.expand(
        [
            ("noc status --noc 1", "Device 0 has no NOC1."),
            ("noc status --noc 3", "Invalid NOC identifier: 3. Must be 0 (NOC0), 1 (NOC1) or 2 (SYSTEM_NOC)."),
            # to_noc_id takes "default_noc"
            (
                "noc status --noc default_noc",
                "Invalid NOC identifier: default_noc. Must be 0 (NOC0), 1 (NOC1) or 2 (SYSTEM_NOC).",
            ),
        ]
    )
    def test_noc_command_errors(self, command: str, message: str):
        with patch.object(noc_command.util, "ERROR") as error:
            self.run_noc_command(command)
        error.assert_called_once_with(message)
        self.umd_device.noc_read.assert_not_called()


if __name__ == "__main__":
    unittest.main()
