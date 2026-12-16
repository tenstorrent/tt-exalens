# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
import io
import unittest

from parameterized import parameterized

from typing import cast

from rich.console import Console

from ttexalens.cli_commands.telemetry import (
    ALERT_STYLES,
    ALERT_TAGS,
    SUMMARY_COLUMNS,
    TAG_GROUPS,
    TagValues,
    alerts,
    group_tags,
    is_shown,
    parse_tags,
    render_summary,
    value_style,
)
from ttexalens.device import Device
from ttexalens.exceptions import TTException
from ttexalens.firmware_telemetry import (
    WORMHOLE_TAG_FORMATS,
    FirmwareTelemetry,
    telemetry_tags_by_id,
    telemetry_tags_map,
)
from ttexalens.util import FirmwareVersion


class TestTelemetryCommand(unittest.TestCase):
    @parameterized.expand([(None,), ("all",)])
    def test_parse_all_tags(self, tags_arg):
        tags = parse_tags(tags_arg)
        self.assertEqual([tag_id for _, tag_id in tags], sorted(telemetry_tags_by_id))
        self.assertEqual([name for name, _ in tags], [tag.name for tag in telemetry_tags_by_id.values()])

    def test_parse_tags_by_name_and_id(self):
        aiclk = telemetry_tags_map["aiclk"]
        heartbeat = telemetry_tags_map["timer_heartbeat"]
        tags = parse_tags(f"AIClk, {heartbeat}, {hex(aiclk)}")
        self.assertEqual(tags, [("aiclk", aiclk), ("timer_heartbeat", heartbeat), ("aiclk", aiclk)])

    def test_parse_umd_alias_gives_firmware_name(self):
        self.assertEqual(parse_tags("number_of_tags,ddr_status"), [("aiclk_ppm_info", 69), ("gddr_status", 22)])

    def test_every_tag_is_in_one_group(self):
        grouped = [tag_id for tag_ids in TAG_GROUPS.values() for tag_id in tag_ids]
        self.assertEqual(sorted(grouped), sorted(telemetry_tags_by_id))

    def test_group_tags_keeps_only_requested(self):
        groups = group_tags(parse_tags("tdp,aiclk,vcore"))
        self.assertEqual(groups, {"Power": [("vcore", 6), ("tdp", 7)], "Clocks": [("aiclk", 14)]})

    @parameterized.expand([("bogus",), ("999",), ("aiclk,",)])
    def test_parse_unknown_tag(self, tags_arg):
        with self.assertRaises(TTException):
            parse_tags(tags_arg)


class TestTelemetryTagFormats(unittest.TestCase):
    @parameterized.expand(
        [
            ("board_id_high", 0x461, "0x00000461 (p300c)"),
            ("asic_temperature", 0x3AAC42, "58.67 °C"),
            ("asic_temperature", 0xFFFF8000, "-0.50 °C"),
            ("vdd_limits", 0x038402BC, "700-900 mV"),
            ("vreg_temperature", 0, "not implemented"),
            ("aiclk", 1350, "1350 MHz"),
            ("eth_live_status", 0x0C143EDF, "alive: 0-4,6-7,9-13; up: 2,4,10-11"),
            ("gddr_status", 0x55555555, "trained 0-7, BIST passed 0-7"),
            ("gddr_status", 0x00030005, "trained 0-1, BIST passed none, BIST failed 0"),
            ("flash_bundle_version", 0x130F0000, "19.15.0"),
            ("gddr_fw_version", 0x00020010, "2.16"),
            ("gddr_fw_version", 0, "not reported"),
            ("gddr_0_1_corr_errs", 0x00000100, "GDDR0: 0 read, 1 write; GDDR1: 0 read, 0 write"),
            ("gddr_6_7_corr_errs", 0x04030201, "GDDR6: 1 read, 2 write; GDDR7: 3 read, 4 write"),
            ("gddr_uncorr_errs", 0, "none"),
            ("gddr_uncorr_errs", 0x8005, "read GDDR 0-1, write GDDR 7"),
            ("l2cpu_fw_version", 0, "not reported"),
            ("fan_rpm", 0xFFFFFFFF, "no fan control"),
            ("enabled_tensix_col", 0x37BF, "0-5,7-10,12-13 (12)"),
            ("noc_translation", 1, "enabled"),
            ("gddr_0_1_temp", 0x383C3A3C, "58/60, 56/60 °C"),
            ("aiclk_arb_min", 0x00010546, "1350 MHz (set by busy)"),
            ("aiclk_arb_max", 0x000A04B0, "1200 MHz (set by host_fmax)"),
            ("enabled_min_arb", 0x3, "fmin, busy"),
            ("aiclk_ppm_info", 0x0001000A, "limited by max arbiter host_fmax"),
            ("aiclk_ppm_info", 0x00000001, "set by min arbiter busy"),
            ("host_aiclk_limit", 0, "not set"),
            ("gddr_mrisc_noc2axi_port", 0xF0000012, "GDDR0-7: 2,1,0,0,0,0,0,off"),
            ("kernel_throttler", 0x02BC0001, "enabled, stop-NOPs at 700 MHz"),
            ("fw_capabilities_0", 0x3, "kernel_nops_at_aiclk_fmin, gddr_therm_trip"),
            ("ccfgovr_state", 0x1D, "bank A standby, bank B applied, override body non-empty"),
        ]
    )
    def test_format(self, tag_name, value, expected):
        self.assertEqual(telemetry_tags_by_id[telemetry_tags_map[tag_name]].format(value), expected)


def tag(name: str) -> int:
    return telemetry_tags_map[name]


class TestTelemetryValueStyle(unittest.TestCase):
    LIMITS: TagValues = {tag("thm_limit_throttle"): 90, tag("tdp_limit_max"): 125, tag("tdc_limit_max"): 500}

    @parameterized.expand(
        [
            ("not published", "tdp", None, "N/A", "dim"),
            ("not set", "host_aiclk_limit", 0, "not set", "dim"),
            ("disabled throttler", "kernel_throttler", 0, "disabled, stop-NOPs at firmware default", "dim"),
            ("normal value", "aiclk", 1350, "1350 MHz", None),
            ("uncorrected errors", "gddr_uncorr_errs", 1, "read GDDR 0", "bold red"),
            ("no uncorrected errors", "gddr_uncorr_errs", 0, "none", "dim"),
            ("thermal trip", "therm_trip_count", 2, "2", "bold red"),
            ("no thermal trip", "therm_trip_count", 0, "0", None),
            ("corrected errors", "gddr_2_3_corr_errs", 3, "GDDR2: 3 read, 0 write; GDDR3: 0 read, 0 write", "yellow"),
            ("smbus errors", "smbus_errors", 1, "1", "yellow"),
            ("gddr trained", "gddr_status", 0x55555555, "", None),
            ("gddr BIST failed", "gddr_status", 0x00030005, "", "bold red"),
            ("cool asic", "asic_temperature", 60 << 16, "60.00 °C", None),
            ("near throttle", "asic_temperature", 82 << 16, "82.00 °C", "yellow"),
            ("at throttle", "asic_temperature", 90 << 16, "90.00 °C", "bold red"),
            ("tdp near limit", "tdp", 115, "115 W", "yellow"),
            ("tdc low", "tdc", 100, "100 A", None),
            ("aiclk at fmax", "aiclk_ppm_info", 0x00010000, "", None),
            ("aiclk capped by tdp", "aiclk_ppm_info", 0x00010001, "", "yellow"),
            ("aiclk set by busy", "aiclk_ppm_info", 0x00000001, "", None),
        ]
    )
    def test_value_style(self, _, tag_name, raw, text, expected):
        self.assertEqual(value_style(tag(tag_name), raw, text, self.LIMITS), expected)

    def test_eth_core_without_heartbeat_is_red(self):
        values: TagValues = {tag("enabled_eth"): 0x3EDF}
        self.assertIsNone(value_style(tag("eth_live_status"), 0x0C143EDF, "", values))
        self.assertEqual(value_style(tag("eth_live_status"), 0x0C143ED0, "", values), "bold red")

    def test_wormhole_status_layouts_are_not_judged(self):
        # A Wormhole status value that would read as errors with the Blackhole bit layout
        values: TagValues = {tag("enabled_eth"): 0xFFFF}
        self.assertEqual(value_style(tag("gddr_status"), 0x222222, "", values), "bold red")
        self.assertIsNone(value_style(tag("gddr_status"), 0x222222, "", values, blackhole=False))
        self.assertIsNone(value_style(tag("eth_live_status"), 0x00FF, "", values, blackhole=False))

    def test_wormhole_status_layouts_are_shown_raw(self):
        self.assertEqual(WORMHOLE_TAG_FORMATS[tag("gddr_status")](0x222222), "0x00222222")
        self.assertEqual(WORMHOLE_TAG_FORMATS[tag("eth_live_status")](0x0C143EDF), "0x0c143edf")
        self.assertEqual(WORMHOLE_TAG_FORMATS[tag("gddr_fw_version")](0x00020010), "0x00020010")
        self.assertEqual(WORMHOLE_TAG_FORMATS[tag("gddr_0_1_corr_errs")](0x100), "0x00000100")
        self.assertEqual(WORMHOLE_TAG_FORMATS[tag("gddr_uncorr_errs")](0x1), "0x00000001")

    def test_hidden_tags(self):
        values: TagValues = {tag("aiclk"): 1350, tag("asic_id"): None, tag("vreg_temperature"): 0}
        self.assertTrue(is_shown(tag("aiclk"), values))
        self.assertFalse(is_shown(tag("asic_id"), values))
        self.assertFalse(is_shown(tag("vreg_temperature"), values))


class FakeBlackhole:
    """Just enough of a Device to format and style telemetry values without hardware."""

    firmware_version = FirmwareVersion(19, 0, 0)

    def __init__(self, id: int):
        self.id = id
        self.firmware_telemetry = FirmwareTelemetry(cast(Device, self))

    def is_blackhole(self) -> bool:
        return True

    def is_wormhole(self) -> bool:
        return False


class TestTelemetrySummary(unittest.TestCase):
    LIMITS: TagValues = {tag("thm_limit_throttle"): 90, tag("tdp_limit_max"): 125, tag("tdc_limit_max"): 500}

    def test_alert_tags_cover_every_styled_tag(self):
        # --summary reads only ALERT_TAGS for its alerts, so no other tag may ever be styled as an alert
        for tag_id in telemetry_tags_by_id:
            for raw in (1, 0x7FFFFFFF, 0xFFFFFFFE, 0xAAAAAAAA, 0x00010001):
                values = {**self.LIMITS, tag("enabled_eth"): 0xFFFF, tag_id: raw}
                if value_style(tag_id, raw, "", values) in ALERT_STYLES:
                    self.assertIn(tag_id, ALERT_TAGS, telemetry_tags_by_id[tag_id].name)

    def test_alerts_list_errors_before_warnings(self):
        device = cast(Device, FakeBlackhole(0))
        values: TagValues = {**self.LIMITS, tag("gddr_2_3_corr_errs"): 1, tag("therm_trip_count"): 1}
        self.assertEqual(alerts(device, values).plain, "therm_trip_count, gddr_2_3_corr_errs")

    def test_no_alerts(self):
        device = cast(Device, FakeBlackhole(0))
        values: TagValues = {**self.LIMITS, tag("asic_temperature"): 60 << 16, tag("gddr_uncorr_errs"): 0}
        self.assertEqual(alerts(device, values).plain, "-")

    def test_row_per_device(self):
        devices = [cast(Device, FakeBlackhole(device_id)) for device_id in range(32)]
        values: dict[int, TagValues] = {
            device.id: {**self.LIMITS, tag("board_id_high"): 0x471, tag("asic_location"): device.id, tag("aiclk"): 1350}
            for device in devices
        }
        console = Console(file=io.StringIO(), width=200, record=True)
        console.print(render_summary(devices, SUMMARY_COLUMNS, values, simple_print=True))
        lines = console.export_text().splitlines()
        rows = [line.split() for line in lines if "galaxy-blackhole" in line]
        self.assertEqual([row[0] for row in rows], [str(device_id) for device_id in range(32)])
        self.assertTrue(all("1350 MHz" in line for line in lines if "galaxy-blackhole" in line))


if __name__ == "__main__":
    unittest.main()
