# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
from dataclasses import dataclass
import time
from typing import Callable

from ttexalens.memory_map import MemoryMapBlockInfo
from ttexalens.register_store import RegisterStore


@dataclass
class AddressRange:
    """`size` bytes of a tile from NoC address `address` on."""

    address: int
    size: int


def noc_address(region: MemoryMapBlockInfo) -> int:
    address = region.memory_block.address.noc_address
    assert address is not None
    return address


def register_address(registers: RegisterStore, name: str) -> int:
    address = registers.get_register_description(name).noc_address
    assert address is not None
    return address


def wait_until(done: Callable[[], bool], timeout: float) -> bool:
    """Asks `done` again and again for up to `timeout` seconds. Returns whether it said yes in that time."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if done():
            return True
    return False


def round_up(value: int, multiple: int) -> int:
    return -(-value // multiple) * multiple
