# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from typing import TYPE_CHECKING

from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device_dump.utils import AddressRange, register_address
from ttexalens.hardware.baby_risc_debug import (
    COMMAND_CONTINUE,
    COMMAND_DEBUG_MODE,
    COMMAND_FLUSH,
    COMMAND_HALT,
    COMMAND_READ_CSR,
    REG_COMMAND,
    REG_COMMAND_ARG_0,
    REG_COMMAND_ARG_1,
    REG_COMMAND_RETURN_VALUE,
    BabyRiscDebug,
)

if TYPE_CHECKING:
    from ttexalens.device import Device


class MultiTileCoreDebug:
    """Halts baby RISC cores, reads their CSRs and sends them to code on many tiles at once, with the register writes
    that BabyRiscDebugHardware makes for one tile. What is done one tile at a time goes through BabyRiscDebug itself.

    `core` is the core on one tile of its block type: its debug registers are at the same addresses on every tile
    of that type, and `locations` say which tiles are meant."""

    def __init__(self, device: Device):
        self.device = device

    @staticmethod
    def changed_addresses(core: BabyRiscDebug) -> list[AddressRange]:
        """The registers of a tile that the dump's use of the debug hardware changes."""
        assert core.debug_hardware is not None
        return [
            AddressRange(core.debug_hardware.RISC_DBG_CNTL0, 4),
            AddressRange(core.debug_hardware.RISC_DBG_CNTL1, 4),
            # The debug bus control register, because reading a core's pc writes it.
            AddressRange(register_address(core.register_store, "RISCV_DEBUG_REG_DBG_BUS_CNTL_REG"), 4),
        ]

    def halt(self, locations: list[OnChipCoordinate], core: BabyRiscDebug) -> None:
        self._write(locations, core, REG_COMMAND, COMMAND_DEBUG_MODE + COMMAND_HALT)

    def continue_at(self, locations: list[OnChipCoordinate], core: BabyRiscDebug, address: int) -> None:
        """Makes halted cores continue at `address`: a flush to the address, then a continue."""
        self._write(locations, core, REG_COMMAND_ARG_1, address)
        self._write(locations, core, REG_COMMAND, COMMAND_DEBUG_MODE + COMMAND_FLUSH)
        self._write(locations, core, REG_COMMAND, COMMAND_DEBUG_MODE + COMMAND_CONTINUE)

    def read_csr(self, locations: list[OnChipCoordinate], core: BabyRiscDebug, csr: int) -> list[int]:
        """Reads CSR `csr` of halted cores, the core on each of these tiles."""
        hardware = core.debug_hardware
        assert hardware is not None
        self._write(locations, core, REG_COMMAND_ARG_0, csr)
        self._write(locations, core, REG_COMMAND, COMMAND_DEBUG_MODE + COMMAND_READ_CSR)
        read = hardware.CONTROL0_READ + REG_COMMAND_RETURN_VALUE
        self.device.noc_write32_to_locations(locations, hardware.RISC_DBG_CNTL0, read, safe_mode=False)
        self.device.noc_write32_to_locations(locations, hardware.RISC_DBG_CNTL0, 0, safe_mode=False)
        return [self.device.noc_read32(location, hardware.RISC_DBG_STATUS1, safe_mode=False) for location in locations]

    def _write(self, locations: list[OnChipCoordinate], core: BabyRiscDebug, register: int, value: int) -> None:
        # The order BabyRiscDebugHardware writes in: the value, the trigger, the trigger off.
        hardware = core.debug_hardware
        assert hardware is not None
        trigger = hardware.CONTROL0_WRITE + register
        self.device.noc_write32_to_locations(locations, hardware.RISC_DBG_CNTL1, value, safe_mode=False)
        self.device.noc_write32_to_locations(locations, hardware.RISC_DBG_CNTL0, trigger, safe_mode=False)
        self.device.noc_write32_to_locations(locations, hardware.RISC_DBG_CNTL0, 0, safe_mode=False)
