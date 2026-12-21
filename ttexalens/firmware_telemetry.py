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

# UMD's TelemetryTag enum is the source of truth for the tags: their IDs and names come from it, and a tag that a
# newer UMD adds shows up here by itself, in hexadecimal until it is given a format below.
# This module holds the encodings that all architectures share. An encoding that one architecture's firmware
# defines is in ttexalens/hardware/<arch>/firmware_telemetry.py.

DISABLED_SENTINEL = 0xFFFFFFFF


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


def fixed_16_16(value: int) -> float:
    """Returns the number that a raw value holds as signed 16.16 fixed point, as temperatures are published."""
    signed = value - (1 << 32) if value & 0x80000000 else value
    return signed / 65536


def _fixed_16_16_celsius(value: int) -> str:
    return f"{fixed_16_16(value):.2f} °C"


def _not_implemented(value: int) -> str:
    return "not implemented"


def _vdd_limits(value: int) -> str:
    return f"{value & 0xFFFF}-{(value >> 16) & 0xFFFF} mV"


def _fan(unit: str) -> Callable[[int], str]:
    return lambda value: "no fan control" if value == DISABLED_SENTINEL else f"{value} {unit}"


def _gddr_pair_temperature(value: int) -> str:
    # Each byte is one die: [7:0] bottom and [15:8] top of the first instance, [23:16] and [31:24] of the second.
    # Shown as top/bottom of the first instance, then top/bottom of the second.
    dies = [(value >> shift) & 0xFF for shift in (0, 8, 16, 24)]
    return f"{dies[1]}/{dies[0]}, {dies[3]}/{dies[2]} °C"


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


@dataclass(frozen=True)
class TelemetryTag:
    """A firmware telemetry tag: its ID and name in UMD, and how to format its value."""

    id: int
    name: str
    format: Callable[[int], str]
    implemented: bool = True  # False for tags the firmware documents as not implemented


_Tag = tt_umd.TelemetryTag

TAG_FORMATS: dict[tt_umd.TelemetryTag, Callable[[int], str]] = {
    _Tag.UPDATE_TELEM_SPEED: _unit("ms"),
    _Tag.VCORE: _unit("mV"),
    _Tag.TDP: _unit("W"),
    _Tag.TDC: _unit("A"),
    _Tag.VDD_LIMITS: _vdd_limits,
    _Tag.THM_LIMIT_SHUTDOWN: _unit("°C"),
    _Tag.ASIC_TEMPERATURE: _fixed_16_16_celsius,
    _Tag.VREG_TEMPERATURE: _not_implemented,
    _Tag.BOARD_TEMPERATURE: _not_implemented,
    _Tag.AICLK: _unit("MHz"),
    _Tag.AXICLK: _unit("MHz"),
    _Tag.ARCCLK: _unit("MHz"),
    _Tag.L2CPUCLK0: _unit("MHz"),
    _Tag.L2CPUCLK1: _unit("MHz"),
    _Tag.L2CPUCLK2: _unit("MHz"),
    _Tag.L2CPUCLK3: _unit("MHz"),
    _Tag.DDR_SPEED: _unit("Mbps"),
    _Tag.DM_APP_FW_VERSION: _version,
    _Tag.DM_BL_FW_VERSION: _version,
    _Tag.FLASH_BUNDLE_VERSION: _version,
    _Tag.CM_FW_VERSION: _version,
    _Tag.L2CPU_FW_VERSION: _version,
    _Tag.FAN_SPEED: _fan("%"),
    _Tag.TIMER_HEARTBEAT: _count,
    _Tag.TELEMETRY_ENUM_COUNT: _count,
    _Tag.ENABLED_TENSIX_COL: _enabled_mask,
    _Tag.ENABLED_ETH: _enabled_mask,
    _Tag.ENABLED_GDDR: _enabled_mask,
    _Tag.ENABLED_L2CPU: _enabled_mask,
    _Tag.NOC_TRANSLATION: _on_off,
    _Tag.FAN_RPM: _fan("RPM"),
    _Tag.GDDR_0_1_TEMP: _gddr_pair_temperature,
    _Tag.GDDR_2_3_TEMP: _gddr_pair_temperature,
    _Tag.GDDR_4_5_TEMP: _gddr_pair_temperature,
    _Tag.GDDR_6_7_TEMP: _gddr_pair_temperature,
    _Tag.MAX_GDDR_TEMP: _unit("°C"),
    _Tag.ASIC_LOCATION: _count,
    _Tag.BOARD_POWER_LIMIT: _unit("W"),
    _Tag.TDC_LIMIT_MAX: _unit("A"),
    _Tag.THM_LIMIT_THROTTLE: _unit("°C"),
    _Tag.TT_FLASH_VERSION: _version,
    _Tag.THERM_TRIP_COUNT: _count,
    _Tag.AICLK_LIMIT_MAX: _unit("MHz"),
    _Tag.TDP_LIMIT_MAX: _unit("W"),
    _Tag.AICLK_ARB_MIN: aiclk_arbiter([]),
    _Tag.AICLK_ARB_MAX: aiclk_arbiter([]),
    _Tag.ENABLED_MIN_ARB: enabled_arbiters([]),
    _Tag.ENABLED_MAX_ARB: enabled_arbiters([]),
}

# Tags that the firmware documents as not implemented
NOT_IMPLEMENTED_TAGS = {_Tag.VREG_TEMPERATURE, _Tag.BOARD_TEMPERATURE}

# NUMBER_OF_TAGS is the size of UMD's enum, not a tag
telemetry_tags_by_id: dict[int, TelemetryTag] = {
    tag.value: TelemetryTag(
        tag.value, tag.name.lower(), TAG_FORMATS.get(tag, format_hex), implemented=tag not in NOT_IMPLEMENTED_TAGS
    )
    for tag in sorted(_Tag, key=lambda tag: tag.value)
    if tag != _Tag.NUMBER_OF_TAGS
}
telemetry_tags_map: dict[str, int] = {tag.name: tag.id for tag in telemetry_tags_by_id.values()}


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
