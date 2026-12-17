# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0

from functools import cached_property
from typing import Callable, Mapping

import tt_umd

from ttexalens.firmware_telemetry import (
    FirmwareTelemetry,
    aiclk_arbiter,
    aiclk_ppm_info,
    bit_list,
    enabled_arbiters,
)

# AICLK arbiters, in the order of enum aiclk_arb_min / aiclk_arb_max in the Blackhole firmware (aiclk_ppm.h)
AICLK_MIN_ARBITERS = ["fmin", "busy"]
AICLK_MAX_ARBITERS = [
    "fmax",
    "tdp",
    "fast_tdc",
    "tdc",
    "thm",
    "board_power",
    "voltage",
    "gddr_thm",
    "doppler_slow",
    "doppler_critical",
    "host_fmax",
]

ETH_LIVE_STATUS = tt_umd.TelemetryTag.ETH_LIVE_STATUS.value
GDDR_STATUS = tt_umd.TelemetryTag.DDR_STATUS.value
ENABLED_ETH = tt_umd.TelemetryTag.ENABLED_ETH.value
GDDR_MRISC_NOC2AXI_PORT = 72  # Not in UMD's TelemetryTag


def _gddr_fw_version(value: int) -> str:
    # Blackhole firmware publishes (major << 16) | minor of the GDDR (MRISC) firmware
    return f"{value >> 16}.{value & 0xFFFF}" if value else "not reported"


def _eth_fw_version(value: int) -> str:
    # The firmware does not document this packing. Blackhole ETH firmware versions read as major.minor.patch bytes.
    return f"{(value >> 16) & 0xFF}.{(value >> 8) & 0xFF}.{value & 0xFF}"


def _eth_live_status(value: int) -> str:
    # [15:0] cores with a live heartbeat, [31:16] links that are up
    return f"alive: {bit_list(value & 0xFFFF)}; up: {bit_list(value >> 16)}"


def _gddr_pair_corrected_errors(first_instance: int) -> Callable[[int], str]:
    # Each byte is one 8-bit counter: [7:0] read and [15:8] write errors of the first instance,
    # [23:16] read and [31:24] write errors of the second.
    def format(value: int) -> str:
        counts = [(value >> shift) & 0xFF for shift in (0, 8, 16, 24)]
        return (
            f"GDDR{first_instance}: {counts[0]} read, {counts[1]} write; "
            f"GDDR{first_instance + 1}: {counts[2]} read, {counts[3]} write"
        )

    return format


class BlackholeFirmwareTelemetry(FirmwareTelemetry):
    """Firmware telemetry of a Blackhole device, with the tag encodings of the Blackhole firmware."""

    @cached_property
    def gddr_instance_count(self) -> int:
        """Returns the number of GDDR instances of the chip: the DRAM banks of UMD's SoC descriptor."""
        return len(self._dram_banks)

    @cached_property
    def gddr_instances(self) -> list[int]:
        """Returns the GDDR instances in use: all instances of the chip but the harvested ones."""
        harvested = {location.to("noc0") for location in self.device.get_block_locations("harvested_dram")}
        return [
            instance
            for instance, bank in enumerate(self._dram_banks)
            if not any((core.x, core.y) in harvested for core in bank)
        ]

    @cached_property
    def _dram_banks(self) -> list[list[tt_umd.tt_xy_pair]]:
        # NOC0 locations of the DRAM cores of each GDDR instance
        return tt_umd.SocArchDescriptor(tt_umd.ARCH.BLACKHOLE).dram_cores

    def _gddr_instance_mask(self, value: int, bit_offset: int) -> int:
        # Collects one flag per GDDR instance in use. Instance i has its flags at bits 2*i and 2*i+1.
        return sum(1 << instance for instance in self.gddr_instances if value & (1 << (bit_offset + 2 * instance)))

    def _gddr_status(self, value: int) -> str:
        # [15:0] training and [31:16] BIST. Of the two bits of an instance, the low one is "done", the high one "error".
        trained, training_error = self._gddr_instance_mask(value, 0), self._gddr_instance_mask(value, 1)
        bist_complete, bist_failed = self._gddr_instance_mask(value, 16), self._gddr_instance_mask(value, 17)
        parts = [f"trained {bit_list(trained)}", f"BIST passed {bit_list(bist_complete & ~bist_failed)}"]
        if training_error:
            parts.append(f"training error {bit_list(training_error)}")
        if bist_failed:
            parts.append(f"BIST failed {bit_list(bist_failed)}")
        return ", ".join(parts)

    def _gddr_uncorrected_errors(self, value: int) -> str:
        # Bit 2*i flags an uncorrected read error of GDDR instance i, bit 2*i+1 an uncorrected write error
        read, write = self._gddr_instance_mask(value, 0), self._gddr_instance_mask(value, 1)
        parts = [f"read GDDR {bit_list(read)}"] if read else []
        parts += [f"write GDDR {bit_list(write)}"] if write else []
        return ", ".join(parts) if parts else "none"

    def _gddr_mrisc_ports(self, value: int) -> str:
        # One nibble per GDDR instance: the NOC2AXI port of its MRISC, or 0xF if it has none
        ports = []
        for instance in range(self.gddr_instance_count):
            port = (value >> (4 * instance)) & 0xF
            if instance not in self.gddr_instances:
                ports.append("harvested")
            else:
                ports.append("off" if port == 0xF else str(port))
        return f"GDDR0-{self.gddr_instance_count - 1}: {','.join(ports)}"

    @cached_property
    def tag_formats(self) -> dict[int, Callable[[int], str]]:
        tags = tt_umd.TelemetryTag
        return {
            ETH_LIVE_STATUS: _eth_live_status,
            GDDR_STATUS: self._gddr_status,
            tags.ETH_FW_VERSION.value: _eth_fw_version,
            tags.GDDR_FW_VERSION.value: _gddr_fw_version,
            tags.GDDR_0_1_CORR_ERRS.value: _gddr_pair_corrected_errors(0),
            tags.GDDR_2_3_CORR_ERRS.value: _gddr_pair_corrected_errors(2),
            tags.GDDR_4_5_CORR_ERRS.value: _gddr_pair_corrected_errors(4),
            tags.GDDR_6_7_CORR_ERRS.value: _gddr_pair_corrected_errors(6),
            tags.GDDR_UNCORR_ERRS.value: self._gddr_uncorrected_errors,
            tags.AICLK_ARB_MIN.value: aiclk_arbiter(AICLK_MIN_ARBITERS),
            tags.AICLK_ARB_MAX.value: aiclk_arbiter(AICLK_MAX_ARBITERS),
            tags.ENABLED_MIN_ARB.value: enabled_arbiters(AICLK_MIN_ARBITERS),
            tags.ENABLED_MAX_ARB.value: enabled_arbiters(AICLK_MAX_ARBITERS),
            # UMD calls tag 69 NUMBER_OF_TAGS, but the firmware publishes AICLK_PPM_INFO there
            69: aiclk_ppm_info(AICLK_MIN_ARBITERS, AICLK_MAX_ARBITERS),
            GDDR_MRISC_NOC2AXI_PORT: self._gddr_mrisc_ports,
        }

    def status_has_error(self, telemetry_tag: int, value: int, values: Mapping[int, int | None]) -> bool:
        if telemetry_tag == GDDR_STATUS:
            # A training error or a BIST failure of a GDDR instance in use
            return bool(self._gddr_instance_mask(value, 1) | self._gddr_instance_mask(value, 17))
        if telemetry_tag == ETH_LIVE_STATUS:
            # An enabled Ethernet core without a live heartbeat
            enabled = values.get(ENABLED_ETH)
            return enabled is not None and bool(enabled & ~value & 0xFFFF)
        return False
