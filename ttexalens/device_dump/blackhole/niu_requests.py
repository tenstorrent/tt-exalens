# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import os
import time
from typing import TYPE_CHECKING

from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device_dump.dump import CaptureStatus
from ttexalens.device_dump.niu_requests import NiuRequests
from ttexalens.device_dump.riscv_programs import A0, T0, T1, T2, T3, T4, T5, T6, ZERO, Copy
from ttexalens.device_dump.utils import AddressRange, register_address
from ttexalens.hardware.riscv_program_writer import RiscvProgramWriter

if TYPE_CHECKING:
    import tt_umd

    from ttexalens.device import Device

# NOC_CTRL values: bit 1 makes the request a write, bits 7 and 13 put it on static virtual channel 1 (NOC_CMD_WR,
# NOC_CMD_VC_STATIC and NOC_CMD_STATIC_VC in tt-metal's noc_parameters.h).
READ_REQUEST = 1 << 7 | 1 << 13
WRITE_REQUEST = READ_REQUEST | 1 << 1
# The NIU splits a larger request into packets of this many bytes.
PACKET_SIZE = 16384
# Seconds to wait for the tiles' data to reach the host.
SEND_TIMEOUT = 1.0
# Bytes of initiator 0's request registers, from the target address on, and of the NIU's counters.
REQUEST_REGISTERS_SIZE = 0x48
COUNTERS_SIZE = 0x100


def _packed_xy(location: OnChipCoordinate) -> int:
    x, y = location.to("translated")
    return int(y) << 6 | int(x)


class BlackholeNiuRequests(NiuRequests):
    """NiuRequests with the request registers of a Blackhole NIU.

    The requests go out on the device's active NOC, through request initiator 0 of that NOC's NIU."""

    def __init__(self, device: Device):
        tensix = device.get_block(device.get_block_locations("functional_workers")[0])
        registers = tensix.get_register_store()
        self.device = device
        self.host_buffer: tt_umd.SystemMemoryBuffer | None = None
        self.pcie = device.get_block_locations("pcie")[0]
        self.target_address_low = register_address(registers, "NOC_TARG_ADDR_LO_CB0")
        self.target_address_mid = register_address(registers, "NOC_TARG_ADDR_MID_CB0")
        self.target_tile = register_address(registers, "NOC_TARG_ADDR_HI_CB0")
        self.return_address_low = register_address(registers, "NOC_RET_ADDR_LO_CB0")
        self.return_address_mid = register_address(registers, "NOC_RET_ADDR_MID_CB0")
        self.return_tile = register_address(registers, "NOC_RET_ADDR_HI_CB0")
        self.packet_tag = register_address(registers, "NOC_PACKET_TAG_CB0")
        self.control = register_address(registers, "NOC_CTRL_CB0")
        self.length = register_address(registers, "NOC_AT_LEN_BE_CB0")
        self.length_high = register_address(registers, "NOC_AT_LEN_BE_1_CB0")
        self.command = register_address(registers, "NOC_CMD_CTRL_CB0")
        self.counters = register_address(registers, "NIU_MST_ATOMIC_RESP_RECEIVED")
        self.read_answers = register_address(registers, "NIU_MST_RD_RESP_RECEIVED")

    def changed_addresses(self) -> list[AddressRange]:
        return [
            AddressRange(self.target_address_low, REQUEST_REGISTERS_SIZE),
            AddressRange(self.counters, COUNTERS_SIZE),
        ]

    def reserve_host_buffer(self, size: int) -> None:
        self.host_buffer = self.device.allocate_sysmem_buffer(size)

    def send_memory(
        self, locations: list[OnChipCoordinate], address: int, size: int
    ) -> list[memoryview | CaptureStatus]:
        """One write request per tile, to the PCIe tile, which puts the bytes in the host buffer. All tiles together
        have SEND_TIMEOUT seconds for their bytes to arrive."""
        assert address % self.SEND_ALIGNMENT == 0 and size % self.SEND_ALIGNMENT == 0
        assert self.host_buffer is not None and len(locations) * size <= self.host_buffer.get_size()
        buffer = self.host_buffer.get_noc_address()
        assert buffer is not None
        # The end of each tile's part of the buffer holds this value until the tile's bytes replace it.
        unwritten = os.urandom(64)
        memory: list[memoryview | CaptureStatus] = []
        sending: list[int] = []
        for index, location in enumerate(locations):
            self.host_buffer.write_to_sysmem(unwritten, (index + 1) * size - len(unwritten))
            if self.device.noc_read32(location, self.command, safe_mode=False) & 1:
                memory.append(CaptureStatus.NIU_BUSY)
                continue
            destination = buffer + index * size
            request = {
                self.target_address_low: address & 0xFFFFFFFF,
                self.target_address_mid: address >> 32,
                self.target_tile: _packed_xy(location),
                self.return_address_low: destination & 0xFFFFFFFF,
                self.return_address_mid: destination >> 32,
                self.return_tile: _packed_xy(self.pcie),
                self.packet_tag: 0,
                self.control: WRITE_REQUEST,
                self.length: size,
                self.length_high: 0,
                self.command: 1,
            }
            for register, value in request.items():
                self.device.noc_write32(location, register, value, safe_mode=False)
            memory.append(CaptureStatus.TIMED_OUT)
            sending.append(index)

        deadline = time.monotonic() + SEND_TIMEOUT
        arrived: set[int] = set()
        while len(arrived) < len(sending) and time.monotonic() < deadline:
            for index in sending:
                end = self.host_buffer.read_from_sysmem(len(unwritten), (index + 1) * size - len(unwritten))
                if bytes(end) != unwritten:
                    arrived.add(index)
        # tt_umd's stub does not say that a SystemMemoryBuffer supports the buffer protocol.
        received = memoryview(self.host_buffer)  # type: ignore[arg-type]
        for index in arrived:
            memory[index] = received[index * size : (index + 1) * size]
        return memory

    def aim_readers(self, readers: list[OnChipCoordinate], targets: list[OnChipCoordinate]) -> None:
        for reader, target in zip(readers, targets):
            self.device.noc_write32(reader, self.target_tile, _packed_xy(target), safe_mode=False)
            self.device.noc_write32(reader, self.return_tile, _packed_xy(reader), safe_mode=False)

    def read_tile_code(self, memory: list[Copy], registers: list[Copy]) -> list[int]:
        """The core waits for the answer to a request before it issues the next."""
        writer = RiscvProgramWriter(0)
        # A0 points at the request registers, T4 counts the answers to expect, T5 is the 1 for the command register.
        writer.append_load_constant_to_register(A0, self.target_address_low)
        writer.append_load_constant_to_register(T5, 1)
        writer.append_sw(ZERO, A0, self._offset(self.return_address_mid))
        writer.append_sw(ZERO, A0, self._offset(self.packet_tag))
        writer.append_sw(ZERO, A0, self._offset(self.length_high))
        writer.append_load_constant_to_register(T3, READ_REQUEST)
        writer.append_sw(T3, A0, self._offset(self.control))
        writer.append_lw(T4, A0, self._offset(self.read_answers))
        for copy in memory:
            writer.append_load_constant_to_register(T3, copy.size)
            writer.append_sw(T3, A0, self._offset(self.length))
            self._append_addresses(writer, copy)
            self._append_request(writer, -(-copy.size // PACKET_SIZE))
        writer.append_load_constant_to_register(T3, 4)
        writer.append_sw(T3, A0, self._offset(self.length))
        for copy in registers:
            self._append_addresses(writer, copy)
            writer.append_load_constant_to_register(T2, copy.size // 4)
            one_word = writer.current_address
            self._append_request(writer, 1)
            writer.append_addi(T0, T0, 4)
            writer.append_addi(T1, T1, 4)
            writer.append_addi(T2, T2, -1)
            writer.append_bne(one_word - writer.current_address, T2, ZERO)
        return writer.instructions

    def _offset(self, address: int) -> int:
        return address - self.target_address_low

    def _append_addresses(self, writer: RiscvProgramWriter, copy: Copy) -> None:
        writer.append_load_constant_to_register(T3, copy.source >> 32)
        writer.append_sw(T3, A0, self._offset(self.target_address_mid))
        writer.append_load_constant_to_register(T0, copy.source & 0xFFFFFFFF)
        writer.append_load_constant_to_register(T1, copy.destination)

    def _append_request(self, writer: RiscvProgramWriter, answers: int) -> None:
        """One request from T0 to T1, once the NIU is free, then the wait for its `answers` answers."""
        free = writer.current_address
        writer.append_lw(T6, A0, self._offset(self.command))
        writer.append_andi(T6, T6, 1)
        writer.append_bne(free - writer.current_address, T6, ZERO)
        writer.append_sw(T0, A0, self._offset(self.target_address_low))
        writer.append_sw(T1, A0, self._offset(self.return_address_low))
        writer.append_sw(T5, A0, self._offset(self.command))
        writer.append_addi(T4, T4, answers)
        answered = writer.current_address
        writer.append_lw(T3, A0, self._offset(self.read_answers))
        writer.append_bne(answered - writer.current_address, T3, T4)
