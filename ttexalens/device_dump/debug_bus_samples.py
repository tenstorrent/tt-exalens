# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from dataclasses import dataclass, replace
import struct
from typing import TYPE_CHECKING, Iterator

from ttexalens.coordinate import OnChipCoordinate
from ttexalens.debug_bus_signal_store import L1MemReg2
from ttexalens.device_dump.utils import AddressRange, noc_address, register_address
from ttexalens.hardware.noc_block import NocBlock

if TYPE_CHECKING:
    from ttexalens.device import Device

# Bytes of one sample: the 128 bits of a signal group.
SAMPLE_SIZE = 16
# What L1 holds where the debug hardware wrote no sample.
NOT_WRITTEN = struct.pack("<I", 0xDEADBEEF) * (SAMPLE_SIZE // 4)
# The debug hardware writes samples only to the first 1 MiB of L1.
SAMPLED_L1_SIZE = 1 << 20

# RISCV_DEBUG_REG_DBG_BUS_CNTL_REG: the enable bit, and where the selected group's daisy selector starts. Its
# signal selector starts at bit 0.
BUS_ENABLED = 1 << 29
DAISY_SEL_SHIFT = 16

# Write modes of RISCV_DEBUG_REG_DBG_L1_MEM_REG2: the address is being set, and each sample goes to the next address.
WRITE_MODE_SET_ADDRESS = 0xF
WRITE_MODE_NEXT_ADDRESS = 1


@dataclass
class SampledGroup:
    """A signal group of the debug bus and the L1 address of its sample."""

    name: str
    daisy_sel: int
    sig_sel: int
    address: int


class DebugBusSamples:
    """Samples the debug bus of Tensix tiles. A tile's debug hardware writes the 128 bits of a signal group into the
    tile's L1 by itself, with no core involved: see tt-isa-documentation, WormholeB0/TensixTile/DebugDaisychain.md.

    `take` samples every group, one after another, on all the tiles at once. The samples go to the `size` bytes of
    L1 from `address` on, in the order of `groups`."""

    def __init__(self, device: Device, block: NocBlock, address: int):
        """`block` is the block of one Tensix tile; the debug bus is the same on every tile. `address` is a 16-byte
        aligned offset in L1."""
        bus = block.debug_bus
        l1 = block.noc_memory_map.find_by_name("l1")
        assert bus is not None and l1 is not None
        registers = block.get_register_store()
        self.device = device
        self.address = address
        self.noc_address = noc_address(l1) + address
        self.control = register_address(registers, "RISCV_DEBUG_REG_DBG_BUS_CNTL_REG")
        self.first_sample = register_address(registers, "RISCV_DEBUG_REG_DBG_L1_MEM_REG0")
        self.write_mode = register_address(registers, "RISCV_DEBUG_REG_DBG_L1_MEM_REG2")
        self.groups = [
            SampledGroup(name, daisy_sel, sig_sel, address + index * SAMPLE_SIZE)
            for index, (name, (daisy_sel, sig_sel)) in enumerate(
                sorted(bus.group_map.items(), key=lambda item: item[1])
            )
        ]
        self.size = len(self.groups) * SAMPLE_SIZE
        assert address % SAMPLE_SIZE == 0 and address + self.size <= SAMPLED_L1_SIZE

    def changed_addresses(self) -> list[AddressRange]:
        """The registers of a tile that `take` changes."""
        return [AddressRange(register, 4) for register in (self.control, self.first_sample, self.write_mode)]

    def take(self, locations: list[OnChipCoordinate]) -> None:
        """Makes these tiles write their samples into L1. A sample that a tile does not write stays NOT_WRITTEN."""
        if not locations:
            return
        self.device.noc_write_to_locations(locations, self.noc_address, NOT_WRITTEN * len(self.groups), safe_mode=False)
        mode = L1MemReg2(write_mode=WRITE_MODE_NEXT_ADDRESS, sampling_interval=0)
        set_address = L1MemReg2(write_mode=WRITE_MODE_SET_ADDRESS, sampling_interval=0)
        # Set once: the hardware moves to the next 16 bytes after each sample.
        self._write(locations, self.write_mode, set_address.encode())
        self._write(locations, self.first_sample, self.address // SAMPLE_SIZE)
        self._write(locations, self.write_mode, mode.encode())
        for group in self.groups:
            # The hardware needs five clock cycles between this write and the trigger; a register write takes longer.
            self._write(locations, self.control, BUS_ENABLED | (group.daisy_sel << DAISY_SEL_SHIFT) | group.sig_sel)
            # The trigger bit going from 0 to 1 writes the sample.
            self._write(locations, self.write_mode, replace(mode, write_trigger=1).encode())
            self._write(locations, self.write_mode, mode.encode())

    def samples_in(self, data: bytes | bytearray | memoryview) -> Iterator[tuple[SampledGroup, bytes | None]]:
        """Splits `data`, the `size` bytes of a tile's L1 from `address` on, into the sample of each group. A sample
        that the tile did not write is None."""
        for group in self.groups:
            start = group.address - self.address
            sample = bytes(data[start : start + SAMPLE_SIZE])
            yield group, None if sample == NOT_WRITTEN else sample

    def _write(self, locations: list[OnChipCoordinate], register: int, value: int) -> None:
        self.device.noc_write32_to_locations(locations, register, value, safe_mode=False)
