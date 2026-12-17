# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0

from functools import cached_property
from typing import Callable

import tt_umd

from ttexalens.firmware_telemetry import FirmwareTelemetry


def _eth_fw_version(value: int) -> str:
    # Packing used by the Tenstorrent kernel driver for Wormhole ETH firmware
    return f"{(value >> 16) & 0xFF}.{(value >> 12) & 0xF}.{value & 0xFFF}"


class WormholeFirmwareTelemetry(FirmwareTelemetry):
    """Firmware telemetry of a Wormhole device.

    Notes:
        The bit layouts of the Ethernet and GDDR status tags, the GDDR firmware version and the GDDR error tags, and
        the AICLK arbiter names, are documented for Blackhole only. Wormhole shows them raw and does not judge them.
    """

    @cached_property
    def tag_formats(self) -> dict[int, Callable[[int], str]]:
        return {tt_umd.TelemetryTag.ETH_FW_VERSION.value: _eth_fw_version}
