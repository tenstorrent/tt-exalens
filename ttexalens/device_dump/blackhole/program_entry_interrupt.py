# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from typing import TYPE_CHECKING

from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device_dump.utils import AddressRange, register_address
from ttexalens.hardware.baby_risc_debug import BabyRiscDebug

if TYPE_CHECKING:
    from ttexalens.device import Device


class ProgramEntryInterrupt:
    """One software interrupt of a Blackhole Tensix tile, with which the host sends a brisc or ncrisc to code of its
    choice (tt-isa-documentation BlackholeA0/TensixTile/PIC.md). The dump uses it for ncrisc, which has no debug
    hardware that could halt it and send it there."""

    def __init__(self, device: Device, core: BabyRiscDebug, number: int):
        """`core` is the brisc or ncrisc on one tile; its registers are at the same addresses on every tile."""
        name = core.risc_info.risc_name.upper()
        self.device = device
        self.number = number
        self.enable = register_address(core.register_store, f"{name}_SW_INT_EN")
        self.taken_number = register_address(core.register_store, f"{name}_INT_NO")
        self.request = register_address(core.register_store, "SW_INT") + 4 * number
        self.handler = register_address(core.register_store, "SW_INT_PC") + 4 * number

    def changed_addresses(self) -> list[AddressRange]:
        """The registers of a Tensix tile that the interrupt's use changes."""
        return [AddressRange(address, 4) for address in (self.enable, self.taken_number, self.request, self.handler)]

    def send_cores_to(self, locations: list[OnChipCoordinate], address: int) -> None:
        """Interrupts the core on these tiles into the code at `address`. A core that takes the interrupt stays in
        it until that code returns from it."""
        self.device.noc_write32_to_locations(locations, self.handler, address, safe_mode=False)
        self.device.noc_write32_to_locations(locations, self.enable, 1 << self.number, safe_mode=False)
        self.device.noc_write32_to_locations(locations, self.request, 1, safe_mode=False)

    def was_taken(self, location: OnChipCoordinate) -> bool:
        return self.device.noc_read32(location, self.taken_number, safe_mode=False) == self.number

    def disable(self, locations: list[OnChipCoordinate]) -> None:
        """Disables the interrupt again, so that a core which has not taken it cannot take it later."""
        self.device.noc_write32_to_locations(locations, self.enable, 0, safe_mode=False)
        self.device.noc_write32_to_locations(locations, self.request, 0, safe_mode=False)
