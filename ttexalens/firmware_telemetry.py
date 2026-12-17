# SPDX-FileCopyrightText: © 2025 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations
from dataclasses import dataclass
from functools import cached_property
from typing import TYPE_CHECKING, Callable, Mapping

import tt_umd

from ttexalens.exceptions import TTException
from ttexalens.util import FirmwareVersion

if TYPE_CHECKING:
    from ttexalens.context import NocId
    from ttexalens.device import Device

# For new firmware version (18.4 or higher) we have same telemetry tags for both wormhole and blackhole
# We no longer support firmware telemetry for firmware versions 18.3 and lower

CUTOFF_FIRMWARE_VERSION = FirmwareVersion(18, 4, 0)

# Tag IDs and names follow the firmware's tag list (tt-system-firmware, group "telemetry_tags").
# UMD's TelemetryTag enum lacks some tags and names some differently; its names stay usable as aliases.
# This module holds the tags and the encodings that all architectures share. An encoding that one
# architecture's firmware defines is in ttexalens/hardware/<arch>/firmware_telemetry.py.

DISABLED_SENTINEL = 0xFFFFFFFF

FIRMWARE_FEATURE_FLAGS = ["kernel_nops_at_aiclk_fmin", "gddr_therm_trip", "extended_board_id"]
CCFGOVR_BANK_STATES = ["empty", "standby", "rejected", "applied"]


def format_hex(value: int) -> str:
    return f"0x{value:08x}"


def _unit(unit: str) -> Callable[[int], str]:
    return lambda value: f"{value} {unit}"


def _count(value: int) -> str:
    return str(value)


def bit_list(mask: int) -> str:
    """Formats set bit positions as compact ranges, for example 0-4,6,9-13."""
    bits = [bit for bit in range(32) if mask & (1 << bit)]
    if not bits:
        return "none"
    ranges: list[str] = []
    first = previous = bits[0]
    for bit in bits[1:] + [-1]:
        if bit != previous + 1:
            ranges.append(str(first) if first == previous else f"{first}-{previous}")
            first = bit
        previous = bit
    return ",".join(ranges)


def _enabled_mask(value: int) -> str:
    count = bin(value).count("1")
    return f"{bit_list(value)} ({count})" if count else "none enabled"


def _version(value: int) -> str:
    if value == 0:
        return "not reported"
    major, minor, patch, build = (value >> 24) & 0xFF, (value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF
    return f"{major}.{minor}.{patch}" + (f".{build}" if build else "")


def _fixed_16_16_celsius(value: int) -> str:
    signed = value - (1 << 32) if value & 0x80000000 else value
    return f"{signed / 65536:.2f} °C"


def _not_implemented(value: int) -> str:
    return "not implemented"


def _vdd_limits(value: int) -> str:
    return f"{value & 0xFFFF}-{(value >> 16) & 0xFFFF} mV"


def _fan(unit: str) -> Callable[[int], str]:
    return lambda value: "no fan control" if value == DISABLED_SENTINEL else f"{value} {unit}"


def _gddr_pair_temperature(first_instance: int) -> Callable[[int], str]:
    # Each byte is one die: [7:0] bottom and [15:8] top of the first instance, [23:16] and [31:24] of the second.
    # Shown as top/bottom of the first instance, then top/bottom of the second.
    def format(value: int) -> str:
        dies = [(value >> shift) & 0xFF for shift in (0, 8, 16, 24)]
        return f"{dies[1]}/{dies[0]}, {dies[3]}/{dies[2]} °C"

    return format


def _on_off(value: int) -> str:
    return "enabled" if value else "disabled"


def _arbiter_name(names: list[str], arbiter: int) -> str:
    return names[arbiter] if arbiter < len(names) else f"arbiter {arbiter}"


def aiclk_arbiter(names: list[str]) -> Callable[[int], str]:
    # Lower 16 bits: frequency in MHz. Upper 16 bits: the arbiter that sets it.
    return lambda value: f"{value & 0xFFFF} MHz (set by {_arbiter_name(names, value >> 16)})"


def enabled_arbiters(names: list[str]) -> Callable[[int], str]:
    def format(value: int) -> str:
        enabled = [_arbiter_name(names, bit) for bit in range(32) if value & (1 << bit)]
        return ", ".join(enabled) if enabled else "none"

    return format


def aiclk_ppm_info(min_names: list[str], max_names: list[str]) -> Callable[[int], str]:
    # union aiclk_targ_freq_info: [15:0] the arbiter that chose the AICLK target, [31:16] the reason.
    # The reason tells which arbiter set chose the target: 0 for a minimum arbiter, 1 for a maximum arbiter.
    def format(value: int) -> str:
        arbiter, reason = value & 0xFFFF, value >> 16
        if reason == 0:
            return f"set by min arbiter {_arbiter_name(min_names, arbiter)}"
        if reason == 1:
            return f"limited by max arbiter {_arbiter_name(max_names, arbiter)}"
        return f"arbiter {arbiter}, reason {reason}"

    return format


def _host_aiclk_limit(value: int) -> str:
    return f"{value} MHz" if value else "not set"


def _kernel_throttler(value: int) -> str:
    stop_nops = value >> 16
    return f"{_on_off(value & 1)}, stop-NOPs at {f'{stop_nops} MHz' if stop_nops else 'firmware default'}"


def _feature_flags(value: int) -> str:
    flags = [
        FIRMWARE_FEATURE_FLAGS[bit] if bit < len(FIRMWARE_FEATURE_FLAGS) else f"bit {bit}"
        for bit in range(32)
        if value & (1 << bit)
    ]
    return ", ".join(flags) if flags else "none"


def _jedec_id(value: int) -> str:
    return f"0x{value:06x}" if value else "not read"


def _ccfgovr_state(value: int) -> str:
    bank_a, bank_b = CCFGOVR_BANK_STATES[value & 0x3], CCFGOVR_BANK_STATES[(value >> 2) & 0x3]
    body = "non-empty" if value & 0x10 else "empty"
    return f"bank A {bank_a}, bank B {bank_b}, override body {body}"


@dataclass(frozen=True)
class TelemetryTag:
    """A firmware telemetry tag: its ID, its name, other accepted names, and how to format its value."""

    id: int
    name: str
    format: Callable[[int], str]
    aliases: tuple[str, ...] = ()
    implemented: bool = True  # False for tags the firmware documents as not implemented


TELEMETRY_TAGS: list[TelemetryTag] = [
    TelemetryTag(1, "board_id_high", format_hex),
    TelemetryTag(2, "board_id_low", format_hex),
    TelemetryTag(3, "asic_id", format_hex),
    TelemetryTag(4, "harvesting_state", format_hex),
    TelemetryTag(5, "update_telem_speed", _unit("ms")),
    TelemetryTag(6, "vcore", _unit("mV")),
    TelemetryTag(7, "tdp", _unit("W")),
    TelemetryTag(8, "tdc", _unit("A")),
    TelemetryTag(9, "vdd_limits", _vdd_limits),
    TelemetryTag(10, "thm_limit_shutdown", _unit("°C")),
    TelemetryTag(11, "asic_temperature", _fixed_16_16_celsius),
    TelemetryTag(12, "vreg_temperature", _not_implemented, implemented=False),
    TelemetryTag(13, "board_temperature", _not_implemented, implemented=False),
    TelemetryTag(14, "aiclk", _unit("MHz")),
    TelemetryTag(15, "axiclk", _unit("MHz")),
    TelemetryTag(16, "arcclk", _unit("MHz")),
    TelemetryTag(17, "l2cpuclk0", _unit("MHz")),
    TelemetryTag(18, "l2cpuclk1", _unit("MHz")),
    TelemetryTag(19, "l2cpuclk2", _unit("MHz")),
    TelemetryTag(20, "l2cpuclk3", _unit("MHz")),
    TelemetryTag(21, "eth_live_status", format_hex),
    TelemetryTag(22, "gddr_status", format_hex, aliases=("ddr_status",)),
    TelemetryTag(23, "gddr_speed", _unit("Mbps"), aliases=("ddr_speed",)),
    TelemetryTag(24, "eth_fw_version", format_hex),
    TelemetryTag(25, "gddr_fw_version", format_hex),
    TelemetryTag(26, "dm_app_fw_version", _version),
    TelemetryTag(27, "dm_bl_fw_version", _version),
    TelemetryTag(28, "flash_bundle_version", _version),
    TelemetryTag(29, "cm_fw_version", _version),
    TelemetryTag(30, "l2cpu_fw_version", _version),
    TelemetryTag(31, "fan_speed", _fan("%")),
    TelemetryTag(32, "timer_heartbeat", _count),
    TelemetryTag(33, "telem_enum_count", _count, aliases=("telemetry_enum_count",)),
    TelemetryTag(34, "enabled_tensix_col", _enabled_mask),
    TelemetryTag(35, "enabled_eth", _enabled_mask),
    TelemetryTag(36, "enabled_gddr", _enabled_mask),
    TelemetryTag(37, "enabled_l2cpu", _enabled_mask),
    TelemetryTag(38, "pcie_usage", format_hex),
    TelemetryTag(39, "input_current", _unit("A")),
    TelemetryTag(40, "noc_translation", _on_off),
    TelemetryTag(41, "fan_rpm", _fan("RPM")),
    TelemetryTag(42, "gddr_0_1_temp", _gddr_pair_temperature(0)),
    TelemetryTag(43, "gddr_2_3_temp", _gddr_pair_temperature(2)),
    TelemetryTag(44, "gddr_4_5_temp", _gddr_pair_temperature(4)),
    TelemetryTag(45, "gddr_6_7_temp", _gddr_pair_temperature(6)),
    TelemetryTag(46, "gddr_0_1_corr_errs", format_hex),
    TelemetryTag(47, "gddr_2_3_corr_errs", format_hex),
    TelemetryTag(48, "gddr_4_5_corr_errs", format_hex),
    TelemetryTag(49, "gddr_6_7_corr_errs", format_hex),
    TelemetryTag(50, "gddr_uncorr_errs", format_hex),
    TelemetryTag(51, "max_gddr_temp", _unit("°C")),
    TelemetryTag(52, "asic_location", _count),
    TelemetryTag(53, "board_power_limit", _unit("W")),
    TelemetryTag(54, "input_power", _unit("W")),
    TelemetryTag(55, "tdc_limit_max", _unit("A")),
    TelemetryTag(56, "thm_limit_throttle", _unit("°C")),
    TelemetryTag(57, "fw_build_date", format_hex),
    TelemetryTag(58, "tt_flash_version", _version),
    TelemetryTag(59, "enabled_tensix_row", _enabled_mask),
    TelemetryTag(60, "therm_trip_count", _count),
    TelemetryTag(61, "asic_id_high", format_hex),
    TelemetryTag(62, "asic_id_low", format_hex),
    TelemetryTag(63, "aiclk_limit_max", _unit("MHz")),
    TelemetryTag(64, "tdp_limit_max", _unit("W")),
    TelemetryTag(65, "aiclk_arb_min", aiclk_arbiter([])),
    TelemetryTag(66, "aiclk_arb_max", aiclk_arbiter([])),
    TelemetryTag(67, "enabled_min_arb", enabled_arbiters([])),
    TelemetryTag(68, "enabled_max_arb", enabled_arbiters([])),
    # UMD calls tag 69 number_of_tags, but the firmware publishes AICLK_PPM_INFO there
    TelemetryTag(69, "aiclk_ppm_info", aiclk_ppm_info([], []), aliases=("number_of_tags",)),
    TelemetryTag(70, "host_aiclk_limit", _host_aiclk_limit),
    TelemetryTag(71, "smbus_errors", _count),
    TelemetryTag(72, "gddr_mrisc_noc2axi_port", format_hex),
    TelemetryTag(73, "gddr_west_io_power", _unit("W")),
    TelemetryTag(74, "gddr_east_io_power", _unit("W")),
    TelemetryTag(75, "kernel_throttler", _kernel_throttler),
    TelemetryTag(76, "nop_start_count", _count),
    TelemetryTag(77, "nop_on_duration", _unit("ms")),
    TelemetryTag(78, "fw_capabilities_0", _feature_flags),
    TelemetryTag(79, "fw_active_config_0", _feature_flags),
    TelemetryTag(80, "flash_jedec_id", _jedec_id),
    TelemetryTag(81, "ccfgovr_state", _ccfgovr_state),
    TelemetryTag(82, "ccfgovr_seq", _count),
    TelemetryTag(83, "board_id_ext_high", format_hex),
    TelemetryTag(84, "board_id_ext_middle", format_hex),
    TelemetryTag(85, "board_id_ext_low", format_hex),
]

def _build_tag_tables() -> tuple[dict[int, TelemetryTag], dict[str, int]]:
    tags_by_id = {tag.id: tag for tag in TELEMETRY_TAGS}
    # Keep tags that only UMD knows, so a newer UMD does not lose them
    for umd_tag in tt_umd.TelemetryTag:
        if umd_tag.value not in tags_by_id:
            tags_by_id[umd_tag.value] = TelemetryTag(umd_tag.value, umd_tag.name.lower(), format_hex)
    names = {name: tag.id for tag in tags_by_id.values() for name in (tag.name, *tag.aliases)}
    for umd_tag in tt_umd.TelemetryTag:
        names.setdefault(umd_tag.name.lower(), umd_tag.value)
    return dict(sorted(tags_by_id.items())), names


telemetry_tags_by_id, telemetry_tags_map = _build_tag_tables()


class FirmwareTelemetry:
    """Firmware telemetry of a specific device."""

    def __init__(self, device: Device):
        self.device = device

    @cached_property
    def tag_formats(self) -> dict[int, Callable[[int], str]]:
        """Returns the formats of the tags that the architecture of the device encodes in its own way, by tag ID."""
        return {}

    @cached_property
    def is_supported(self) -> bool:
        """Returns whether the device firmware is new enough to serve telemetry."""
        return self.device.firmware_version >= CUTOFF_FIRMWARE_VERSION

    @property
    def telemetry_tags(self) -> dict[str, int]:
        """Returns the telemetry tags map, raising if the firmware is too old to serve telemetry."""
        if not self.is_supported:
            raise TTException(
                f"We no longer support firmware telemetry for firmware versions 18.3 and lower. This device is running firmware version {self.device.firmware_version}"
            )
        return telemetry_tags_map

    @property
    def telemetry_tag_ids(self) -> set[int]:
        """Returns the set of known telemetry tag IDs."""
        return set(self.telemetry_tags.values())

    def has_telemetry_tag_id(self, tag_id: int) -> bool:
        """Returns whether the given telemetry tag ID exists."""
        return tag_id in self.telemetry_tag_ids

    def get_telemetry_tag_id(self, tag_name: str) -> int | None:
        """Returns the telemetry tag ID for a given tag name, or None if there is no such tag."""
        return self.telemetry_tags.get(tag_name.lower())

    def get_tag(self, telemetry_tag: int | str) -> TelemetryTag:
        """Returns the telemetry tag with the given name or ID, raising TTException if there is no such tag."""
        if isinstance(telemetry_tag, str):
            telemetry_tag_id = self.get_telemetry_tag_id(telemetry_tag)
            if telemetry_tag_id is None:
                raise TTException(f"Telemetry tag {telemetry_tag} does not exist.")
        else:
            if not self.has_telemetry_tag_id(telemetry_tag):
                raise TTException(f"Telemetry tag ID {telemetry_tag} does not exist.")
            telemetry_tag_id = telemetry_tag
        return telemetry_tags_by_id[telemetry_tag_id]

    def is_entry_available(self, telemetry_tag: int | str, noc_id: NocId | None = None) -> bool:
        """Returns whether the device firmware publishes the given telemetry tag."""
        return self.device.is_firmware_telemetry_entry_available(noc_id, self.get_tag(telemetry_tag).id)

    def read_entry(self, telemetry_tag: int | str, noc_id: NocId | None = None) -> int:
        """Reads a telemetry entry, given either its tag name or its tag ID.

        Args:
            telemetry_tag (int | str): Name or ID of the tag to read.
            noc_id (NocId, optional): NOC ID to use. If None, the device's active NOC is used.

        Returns:
            int: Value of the telemetry entry.
        """
        tag = self.get_tag(telemetry_tag)

        # Each firmware version publishes only some of the tags.
        if not self.device.is_firmware_telemetry_entry_available(noc_id, tag.id):
            raise TTException(
                f"Telemetry tag {tag.name} ({tag.id}) is not available on device {self.device.id} "
                f"with firmware version {self.device.firmware_version}."
            )

        return self.device.read_firmware_telemetry_entry(noc_id, tag.id)

    def format_entry(self, telemetry_tag: int | str, value: int) -> str:
        """Formats a telemetry value for display, in the units and encoding of its tag.

        Args:
            telemetry_tag (int | str): Name or ID of the tag the value was read from.
            value (int): Raw value of the telemetry entry.

        Returns:
            str: The value in the units of the tag, or decoded into its fields.
        """
        tag = self.get_tag(telemetry_tag)
        return self.tag_formats.get(tag.id, tag.format)(value)

    def status_has_error(self, telemetry_tag: int, value: int, values: Mapping[int, int | None]) -> bool:
        """Returns whether the value of a status tag reports an error.

        Args:
            telemetry_tag (int): ID of the tag the value was read from.
            value (int): Raw value of the telemetry entry.
            values (Mapping[int, int | None]): Raw values of other tags of the same device, by tag ID.

        Returns:
            bool: True if the status reports an error. False if the architecture does not define the tag's layout.
        """
        return False
