# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from abc import abstractmethod

from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device_dump.dump import CaptureStatus
from ttexalens.device_dump.riscv_programs import Copy
from ttexalens.device_dump.utils import AddressRange


class NiuRequests:
    """Makes the NIUs of Tensix tiles move data.

    Every tile has an NIU, its interface to the NoC. Whoever writes the NIU's request registers (which tile and
    address to access, where the data goes, how many bytes) and then its command register makes the NIU send that
    request. Normally a tile's own core does. Here the host writes them for the request with which a tile sends its
    memory to the host (send_memory). For the requests with which a tile reads another tile, the host writes which
    tile (aim_readers) and a core of the tile writes the rest (read_tile_code): that takes one request per 4 bytes
    of registers.

    The request registers are laid out differently on each chip, so each chip has its own class: see
    blackhole/niu_requests.py."""

    # What a tile sends starts at a multiple of this and has a multiple of this many bytes. What a tile reads
    # from another tile goes to an address that equals the address it comes from, modulo this.
    SEND_ALIGNMENT = 64

    @abstractmethod
    def changed_addresses(self) -> list[AddressRange]:
        """The registers of a Tensix tile that the requests change."""
        pass

    @abstractmethod
    def reserve_host_buffer(self, size: int) -> None:
        """Gets the host ready to receive up to `size` bytes in one send_memory. Raises if it cannot."""
        pass

    @abstractmethod
    def send_memory(
        self, locations: list[OnChipCoordinate], address: int, size: int
    ) -> list[memoryview | CaptureStatus]:
        """Each tile sends `size` bytes of its own memory at `address` to the host. Returns each tile's bytes, or
        why it has none: NIU_BUSY for a tile whose NIU was busy, TIMED_OUT for one whose bytes did not arrive in
        time. The bytes are where the host received them, not a copy: the next send_memory overwrites them."""
        pass

    @abstractmethod
    def aim_readers(self, readers: list[OnChipCoordinate], targets: list[OnChipCoordinate]) -> None:
        """Sets the NIU of reader i so that the requests its core issues go to target i and are answered to the
        reader."""
        pass

    @abstractmethod
    def read_tile_code(self, memory: list[Copy], registers: list[Copy]) -> list[int]:
        """Code with which a core makes its tile's NIU read from the tile that aim_readers set, into the tile's own
        memory: each of `memory` in one request, `registers` 4 bytes per request."""
        pass
