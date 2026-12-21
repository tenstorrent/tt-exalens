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
from ttexalens.hardware.quasar.smn_registers import smn_register_map

# Tensix tile at NOC0 (0, 1), as in a Quasar 1x3 model. NOC_NODE_ID has x in bits 5:0 and y in bits 11:6.
WORKER_NOC0 = (0, 1)
NODE_ID_VALUE = (WORKER_NOC0[1] << 6) | WORKER_NOC0[0]
# SMN_FRAME_CNT of the tile's SMN node: frames sent in bits 31:0, frames received in bits 63:32
FRAME_CNT_ADDRESS = 0x030100B8
FRAMES_SENT = 0x12345678
FRAMES_RECEIVED = 0x9ABCDEF0
FRAME_ERR_CNT_ADDRESS = 0x030100C0
FRAME_ERRORS = 3
ECC_ERR_CNT_ADDRESS = 0x030178C0
ECC_ERRORS = 5
# What the mocked UMD reads at these addresses. Other addresses read NODE_ID_VALUE.
REGISTER_VALUES = {
    FRAME_CNT_ADDRESS: (FRAMES_RECEIVED << 32) | FRAMES_SENT,
    FRAME_ERR_CNT_ADDRESS: FRAME_ERRORS,
    ECC_ERR_CNT_ADDRESS: ECC_ERRORS,
}


class TestQuasarWorkerNocRegisters(unittest.TestCase):
    """
    NOC registers of a Quasar Tensix tile, read through QuasarDevice with UMD mocked and safe mode on: the NIU's
    through NOC0 and the SMN node's through SYSTEM_NOC.
    """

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
        if address in REGISTER_VALUES:
            buffer[:] = REGISTER_VALUES[address].to_bytes(len(buffer), "little")
        else:
            buffer[:4] = NODE_ID_VALUE.to_bytes(4, "little")

    def read(self, noc_id: NocId, register_name: str) -> tuple[int, NocId, bool, int]:
        """
        Reads the register through the store of noc_id. Returns address, NOC, register_access and size of UMD's read.
        """
        self.umd_device.noc_read.reset_mock()
        self.block.get_register_store(noc_id).read_register(register_name)
        read_noc_id, noc_x, noc_y, address, buffer = self.umd_device.noc_read.call_args.args[:5]
        self.assertEqual((noc_x, noc_y), WORKER_NOC0)
        return address, read_noc_id, self.umd_device.noc_read.call_args.kwargs["register_access"], len(buffer)

    def test_noc_node_id(self):
        """tt-triage's check_noc_locations: NOC_NODE_ID of the worker, through NOC0."""
        self.assertEqual(self.block.get_register_store(NocId.NOC0).read_register("NOC_NODE_ID"), NODE_ID_VALUE)
        self.assertEqual(self.read(NocId.NOC0, "NOC_NODE_ID"), (0x02000064, NocId.NOC0, True, 4))

    def test_system_noc_store_has_no_niu_registers(self):
        """The SMN has no NIU: the SYSTEM_NOC store has the SMN node's registers instead."""
        store = self.block.get_register_store(NocId.SYSTEM_NOC)
        self.assertEqual(set(niu_register_map) & set(store.get_register_names()), set())
        with self.assertRaises(ValueError):
            store.read_register("NOC_NODE_ID")

    @parameterized.expand([(0,), (1,), (2,), (3,)])
    def test_command_buffer_cmd_ctrl(self, command_buffer: int):
        """tt-triage's check_cb_inactive: NOC_CMD_CTRL of each command buffer."""
        address = self.read(NocId.NOC0, f"NOC_CMD_CTRL_CB{command_buffer}")[0]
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

    @parameterized.expand(
        [
            # Addresses from the RTL's overlay/meta/registers/svh/smn_reg.svh
            ("SMN_MST_CTRL", 0x03010000),
            ("SMN_MST_ERROR_STATUS", 0x03010050),
            ("SMN_FRAME_ERR_CNT", 0x030100C0),
            ("SMN_MBOX_STATUS_1", 0x03017110),
            ("SMN_SLV_SCRATCH_REG_7", 0x03017838),
            ("SMN_SLV_ECC_ERR_CNT", 0x030178C0),
            ("SMN_SLV_FIREWALL_LOCAL_MST_3_END_ADDR", 0x03017998),
            ("SMN_SLV_TILE_RESET", 0x030179B0),
            ("SMN_SLV_NODE_COORD_OVERRIDE", 0x03017A20),
            ("SMN_NOC_SEC_X_Y", 0x03018000),
            ("SMN_NOC_SEC_ATTRIBUTE_7", 0x030180F8),
            ("SMN_NOC_SEC_POP_VIOLATION_FIFO", 0x03018130),
        ]
    )
    def test_smn_register_address(self, register_name: str, address: int):
        """SMN node registers are 64-bit, read through SYSTEM_NOC."""
        self.assertEqual(self.read(NocId.SYSTEM_NOC, register_name), (address, NocId.SYSTEM_NOC, True, 8))

    def test_smn_map_leaves_out_registers_whose_reads_fail_or_have_an_effect(self):
        """
        The noc command reads every register of a NOC. Reads of MAIN, ADDR_TRANS, SMN_MST_CMD_BUF_REG0/1 and the
        queues (0x1000-0x6FFF) or of D2D (from 0x9000) get a decode error. Reading SMN_MBOXR pops the mailbox and
        reading SMN_MBOX_ERROR clears it. SMN_MBOXW and SMN_MBOX_CTRL are write-only.
        """
        offsets = {description.offset for description in smn_register_map.values()}
        self.assertEqual({offset for offset in offsets if 0x1000 <= offset < 0x7000 or offset >= 0x9000}, set())
        # SMN_MBOXW, SMN_MBOXR, SMN_MBOX_ERROR and SMN_MBOX_CTRL of mailboxes 0 and 1
        self.assertEqual(offsets & {0x7000, 0x7008, 0x7018, 0x7048, 0x7100, 0x7108, 0x7118, 0x7148}, set())
        # The other 148 registers, SMN_FRAME_CNT as two
        self.assertEqual(len(smn_register_map), 149)

    def test_smn_frame_counters(self):
        """SMN_FRAME_CNT counts the frames sent in bits 31:0 and the frames received in bits 63:32."""
        store = self.block.get_register_store(NocId.SYSTEM_NOC)
        self.assertEqual(store.read_register("SMN_FRAME_CNT_SENT"), FRAMES_SENT)
        self.assertEqual(store.read_register("SMN_FRAME_CNT_RECEIVED"), FRAMES_RECEIVED)

    def test_niu_registers_are_read_only_in_safe_mode(self):
        """Writing NOC_CMD_CTRL starts a NOC transaction, so safe mode must not allow it."""
        with self.assertRaises(UnsafeAccessException):
            self.block.get_register_store(NocId.NOC0).write_register("NOC_CMD_CTRL_CB0", 1)
        self.umd_device.noc_write.assert_not_called()

    def test_smn_noc_security_registers_are_read_only_in_safe_mode(self):
        """Writing the NOC security registers can fence the NOC off, so safe mode must not allow it."""
        store = self.block.get_register_store(NocId.SYSTEM_NOC)
        store.read_register("SMN_NOC_SEC_FENCE_ENABLE")
        with self.assertRaises(UnsafeAccessException):
            store.write_register("SMN_NOC_SEC_FENCE_ENABLE", 1)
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

    @parameterized.expand([(None,), (NocId.NOC0,), (NocId.SYSTEM_NOC,)])
    def test_neo_store(self, noc_id: NocId | None):
        for neo in self.block.neos:
            self.assertIs(self.block.get_register_store(noc_id, neo.neo_id), neo.register_store)

    def test_noc1_is_invalid(self):
        with self.assertRaises(ValueError):
            self.block.get_register_store(NocId.NOC1)

    @parameterized.expand([(niu_register_map,), (smn_register_map,)])
    def test_noc_and_overlay_register_names_differ(self, noc_register_map: dict):
        """The store of a NOC has both maps, so a shared name would hide one of the registers."""
        self.assertEqual(set(noc_register_map) & set(overlay_register_map), set())

    def run_noc_command(self, command: str) -> tuple[set[tuple[NocId, str]], Mock]:
        """
        Runs the noc command on the worker, the current device and location, as the CLI does. Returns the NOC and the
        register block of each read, and the mock of util.ERROR.
        """
        ui_state = Mock()
        ui_state.current_device = self.device
        ui_state.current_location.change_device.return_value = self.location
        self.umd_device.noc_read.reset_mock()
        with patch.object(noc_command.util, "ERROR") as error:
            noc_command.run(command, Mock(spec=Context), ui_state)
        reads = set()
        for call in self.umd_device.noc_read.call_args_list:
            noc_id, address = call.args[0], call.args[3]
            if 0x02000000 <= address < 0x02002000:
                reads.add((noc_id, "NIU"))
            elif 0x03010000 <= address < 0x03019000:
                reads.add((noc_id, "SMN"))
            else:
                reads.add((noc_id, hex(address)))
        return reads, error

    @parameterized.expand(
        [
            ("noc",),
            ("noc status",),
            ("noc all",),
            ("noc register --search * --max all",),
            ("noc register NOC_NODE_ID,SMN_SLV_TILE_RESET",),
        ]
    )
    def test_noc_command_shows_each_noc(self, command: str):
        """Without --noc, the noc command shows each NOC of the device: NOC0's NIU and SYSTEM_NOC's SMN node."""
        reads, error = self.run_noc_command(command)
        self.assertEqual(reads, {(NocId.NOC0, "NIU"), (NocId.SYSTEM_NOC, "SMN")})
        error.assert_not_called()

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
        expected_reads: set[tuple[NocId, int | None]] = set()
        for noc_id, register_map in ((NocId.NOC0, niu_register_map), (NocId.SYSTEM_NOC, smn_register_map)):
            store = self.block.get_register_store(noc_id)
            expected_reads.update((noc_id, store.get_register_description(name).noc_address) for name in register_map)
        with patch.object(noc_command, "display_grouped_data") as display_grouped_data:
            self.run_noc_command("noc all")
        tables = display_grouped_data.call_args.args[0]
        self.assertEqual(list(tables), ["NOC0 Registers", "SYSTEM_NOC Registers"])
        self.assertEqual({name for name, _, _ in tables["NOC0 Registers"]}, set(niu_register_map))
        self.assertEqual({name for name, _, _ in tables["SYSTEM_NOC Registers"]}, set(smn_register_map))
        reads = {(call.args[0], call.args[3]) for call in self.umd_device.noc_read.call_args_list}
        self.assertEqual(reads, expected_reads)

    @parameterized.expand(
        [
            ("noc register NOC_NODE_ID", {(NocId.NOC0, "NIU")}),
            ("noc register SMN_SLV_TILE_RESET", {(NocId.SYSTEM_NOC, "SMN")}),
            ("noc register --search NOC_NODE*", {(NocId.NOC0, "NIU")}),
            ("noc register --search SMN_FRAME*", {(NocId.SYSTEM_NOC, "SMN")}),
        ]
    )
    def test_noc_command_shows_the_nocs_with_the_registers(self, command: str, expected_reads: set):
        """Without --noc, a register is shown for the NOCs that have it, with no error for the others."""
        reads, error = self.run_noc_command(command)
        self.assertEqual(reads, expected_reads)
        error.assert_not_called()

    def test_noc_register_search_hints_once(self):
        """The search covers the registers of all NOCs at once, so the hint to raise --max is printed once."""
        with patch("builtins.print") as print_mock:
            self.run_noc_command("noc register --search *")
        hints = [call for call in print_mock.call_args_list if "There are matches remaining" in str(call.args[0])]
        self.assertEqual(len(hints), 1)

    @parameterized.expand(
        [
            ("noc --noc 0", NocId.NOC0, "NIU"),
            ("noc status --noc 2", NocId.SYSTEM_NOC, "SMN"),
            ("noc status --noc system_noc", NocId.SYSTEM_NOC, "SMN"),
            ("noc register --search *_STATUS* --noc 2", NocId.SYSTEM_NOC, "SMN"),
        ]
    )
    def test_noc_command_with_noc(self, command: str, noc_id: NocId, registers: str):
        reads, error = self.run_noc_command(command)
        self.assertEqual(reads, {(noc_id, registers)})
        error.assert_not_called()

    def test_noc_register_search_with_noc(self):
        """docopt took the value of --noc for the value of --max when --max was not given."""
        _, error = self.run_noc_command("noc register --search NOC_NODE_ID --noc 0")
        error.assert_not_called()
        reads = {(call.args[0], call.args[3]) for call in self.umd_device.noc_read.call_args_list}
        self.assertEqual(reads, {(NocId.NOC0, 0x02000064)})

    def test_noc_status_of_system_noc_shows_smn_counters(self):
        """For SYSTEM_NOC, noc status shows the SMN node's frame and error counters."""
        with patch.object(noc_command, "display_grouped_data") as display_grouped_data:
            _, error = self.run_noc_command("noc status --noc 2")
        error.assert_not_called()
        self.assertEqual(
            display_grouped_data.call_args.args[0],
            {
                "Frame Counters": [
                    ("frames sent", FRAME_CNT_ADDRESS, FRAMES_SENT),
                    ("frames received", FRAME_CNT_ADDRESS, FRAMES_RECEIVED),
                ],
                "Error Counters": [
                    ("frames with errors", FRAME_ERR_CNT_ADDRESS, FRAME_ERRORS),
                    ("ECC errors", ECC_ERR_CNT_ADDRESS, ECC_ERRORS),
                ],
            },
        )

    @parameterized.expand(
        [
            # A Quasar DRAM tile's SYSTEM_NOC store has the NIU registers, as NOC0's store has
            (NocId.NOC0, ["Transaction Counters (Sent)", "Transaction Counters (Received)"]),
            (NocId.SYSTEM_NOC, ["Frame Counters", "Error Counters"]),
        ]
    )
    def test_noc_status_shows_the_counters_of_the_store(self, store_noc_id: NocId, groups: list[str]):
        """noc status shows the NIU's or the SMN node's counters, whichever the NOC's store has."""
        store = self.block.get_register_store(store_noc_id)
        with patch.object(self.block, "get_register_store", return_value=store):
            status_registers = noc_command.get_noc_status_registers(self.location, self.device, NocId.SYSTEM_NOC)
        self.assertEqual(list(status_registers), groups)

    def test_noc_status_without_counters(self):
        with patch.object(self.block, "get_register_store", return_value=self.block.overlay.register_store):
            reads, error = self.run_noc_command("noc status --noc 2")
        error.assert_called_once_with("No status registers for SYSTEM_NOC")
        self.assertEqual(reads, set())

    @parameterized.expand(
        [
            ("noc status --noc 1", "Device 0 has no NOC1."),
            ("noc status --noc 3", "Invalid NOC identifier: 3. Must be 0 (NOC0), 1 (NOC1) or 2 (SYSTEM_NOC)."),
            # to_noc_id takes "default_noc"
            (
                "noc status --noc default_noc",
                "Invalid NOC identifier: default_noc. Must be 0 (NOC0), 1 (NOC1) or 2 (SYSTEM_NOC).",
            ),
            (
                "noc register NOC_NODE_ID --noc 2",
                "The following register names are invalid for SYSTEM_NOC: NOC_NODE_ID",
            ),
            (
                "noc register NO_SUCH_REGISTER",
                "The following register names are invalid for NOC0, SYSTEM_NOC: NO_SUCH_REGISTER",
            ),
            ("noc register ,", "No register names provided"),
        ]
    )
    def test_noc_command_errors(self, command: str, message: str):
        """NOC1, which Quasar does not have, invalid NOCs, and register names that the NOCs do not have."""
        reads, error = self.run_noc_command(command)
        self.assertEqual(reads, set())
        error.assert_called_once_with(message)


if __name__ == "__main__":
    unittest.main()
