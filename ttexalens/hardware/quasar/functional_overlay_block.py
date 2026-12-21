# SPDX-FileCopyrightText: © 2025 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from functools import cache, cached_property
from typing import TYPE_CHECKING

from ttexalens.context import NocId
from ttexalens.hardware.baby_risc_info import BabyRiscInfo
from ttexalens.hardware.device_address import DeviceAddress
from ttexalens.hardware.memory_block import MemoryBlock
from ttexalens.memory_map import MemoryMapBlockInfo
from ttexalens.hardware.quasar.functional_overlay_registers import (
    SmnRegisterDescription,
    ControlStatusRegisterDescription,
    ClusterControlRegisterDescription,
    NeoRegisterDescription,
    OverlayLlkTileCountersRegisterDescription,
    RoccAcellRegisterDescription,
    BusErrorUnitRegisterDescription,
    WatchdogTimerRegisterDescription,
    ClintRegisterDescription,
    PlicRegisterDescription,
    register_map,
)
from ttexalens.hardware.quasar.rocket_core_debug import QuasarRocketCoreDebug
from ttexalens.hardware.quasar.functional_overlay_registers_description import (
    OverlayRegistersDescription,
    overlay_registers_description,
)
from ttexalens.hardware.risc_debug import RiscDebug
from ttexalens.register_store import (
    DebugRegisterDescription,
    RegisterDescription,
    RegisterStore,
)

if TYPE_CHECKING:
    from ttexalens.hardware.quasar.functional_worker_block import QuasarFunctionalWorkerBlock


def get_overlay_register_base_address(register_description: RegisterDescription) -> DeviceAddress:
    if isinstance(register_description, ClusterControlRegisterDescription):
        return DeviceAddress(noc_address=0x03000000)
    elif isinstance(register_description, ControlStatusRegisterDescription):
        return DeviceAddress(noc_address=0x03000200)
    elif isinstance(register_description, OverlayLlkTileCountersRegisterDescription):
        return DeviceAddress(noc_address=0x03003000)
    elif isinstance(register_description, RoccAcellRegisterDescription):
        return DeviceAddress(noc_address=0x03004000)
    elif isinstance(register_description, DebugRegisterDescription):
        return DeviceAddress(noc_address=0x0300A000)
    elif isinstance(register_description, SmnRegisterDescription):
        return DeviceAddress(
            noc_address=0x03010000, noc_id=NocId.SYSTEM_NOC
        )  # These registers are only available through SMN
    elif isinstance(register_description, NeoRegisterDescription):
        return DeviceAddress(noc_address=0x03020000)
    elif isinstance(register_description, BusErrorUnitRegisterDescription):
        return DeviceAddress(noc_address=0x04000000)
    elif isinstance(register_description, WatchdogTimerRegisterDescription):
        return DeviceAddress(noc_address=0x04008000)
    elif isinstance(register_description, ClintRegisterDescription):
        return DeviceAddress(noc_address=0x04020000)
    elif isinstance(register_description, PlicRegisterDescription):
        return DeviceAddress(noc_address=0x08000000)
    else:
        raise ValueError(f"Unknown register description type: {type(register_description)}")


register_store_initialization = RegisterStore.create_initialization(register_map, get_overlay_register_base_address)


class QuasarFunctionalOverlayBlock:
    """
    Represents the Quasar overlay cluster: 8 in-order 64-bit Rocket RISC-V
    data-movement cores sharing a 128 KB L2 cache and a 4 MB SRAM region.
    """

    def __init__(self, noc_block: QuasarFunctionalWorkerBlock):
        self.noc_block = noc_block

        self.register_store = RegisterStore(register_store_initialization, noc_block.location)

        self.rocket0 = BabyRiscInfo(
            risc_name="rocket0",
            risc_id=0,
            noc_block=noc_block,
            neo_id=None,
            l1=noc_block.l1,
            max_watchpoints=0,
            reset_flag_shift=8,
            default_code_start_address=None,
            code_start_address_register="TT_CLUSTER_CTRL_RESET_VECTOR_0",
            code_start_address_enable_register=None,
            debug_hardware_present=True,
        )
        self.rocket1 = BabyRiscInfo(
            risc_name="rocket1",
            risc_id=1,
            noc_block=noc_block,
            neo_id=None,
            l1=noc_block.l1,
            max_watchpoints=0,
            reset_flag_shift=9,
            default_code_start_address=None,
            code_start_address_register="TT_CLUSTER_CTRL_RESET_VECTOR_1",
            code_start_address_enable_register=None,
            debug_hardware_present=True,
        )
        self.rocket2 = BabyRiscInfo(
            risc_name="rocket2",
            risc_id=2,
            noc_block=noc_block,
            neo_id=None,
            l1=noc_block.l1,
            max_watchpoints=0,
            reset_flag_shift=10,
            default_code_start_address=None,
            code_start_address_register="TT_CLUSTER_CTRL_RESET_VECTOR_2",
            code_start_address_enable_register=None,
            debug_hardware_present=True,
        )
        self.rocket3 = BabyRiscInfo(
            risc_name="rocket3",
            risc_id=3,
            noc_block=noc_block,
            neo_id=None,
            l1=noc_block.l1,
            max_watchpoints=0,
            reset_flag_shift=11,
            default_code_start_address=None,
            code_start_address_register="TT_CLUSTER_CTRL_RESET_VECTOR_3",
            code_start_address_enable_register=None,
            debug_hardware_present=True,
        )
        self.rocket4 = BabyRiscInfo(
            risc_name="rocket4",
            risc_id=4,
            noc_block=noc_block,
            neo_id=None,
            l1=noc_block.l1,
            max_watchpoints=0,
            reset_flag_shift=12,
            default_code_start_address=None,
            code_start_address_register="TT_CLUSTER_CTRL_RESET_VECTOR_4",
            code_start_address_enable_register=None,
            debug_hardware_present=True,
        )
        self.rocket5 = BabyRiscInfo(
            risc_name="rocket5",
            risc_id=5,
            noc_block=noc_block,
            neo_id=None,
            l1=noc_block.l1,
            max_watchpoints=0,
            reset_flag_shift=13,
            default_code_start_address=None,
            code_start_address_register="TT_CLUSTER_CTRL_RESET_VECTOR_5",
            code_start_address_enable_register=None,
            debug_hardware_present=True,
        )
        self.rocket6 = BabyRiscInfo(
            risc_name="rocket6",
            risc_id=6,
            noc_block=noc_block,
            neo_id=None,
            l1=noc_block.l1,
            max_watchpoints=0,
            reset_flag_shift=14,
            default_code_start_address=None,
            code_start_address_register="TT_CLUSTER_CTRL_RESET_VECTOR_6",
            code_start_address_enable_register=None,
            debug_hardware_present=True,
        )
        self.rocket7 = BabyRiscInfo(
            risc_name="rocket7",
            risc_id=7,
            noc_block=noc_block,
            neo_id=None,
            l1=noc_block.l1,
            max_watchpoints=0,
            reset_flag_shift=15,
            default_code_start_address=None,
            code_start_address_register="TT_CLUSTER_CTRL_RESET_VECTOR_7",
            code_start_address_enable_register=None,
            debug_hardware_present=True,
        )

        self.noc_memory_list: list[MemoryMapBlockInfo] = [
            MemoryMapBlockInfo(
                "overlay_cluster_control",
                MemoryBlock(0x1000, DeviceAddress(noc_address=0x03000000)),
                safe_to_read=True,
                safe_to_write=True,
            ),
            MemoryMapBlockInfo(
                "overlay_llk_tile_counters",
                MemoryBlock(0x1000, DeviceAddress(noc_address=0x03003000)),
                safe_to_read=True,
                safe_to_write=True,
            ),
            MemoryMapBlockInfo(
                "overlay_rocc_accel", MemoryBlock(0x6000, DeviceAddress(noc_address=0x03004000)), safe_to_read=True
            ),
            MemoryMapBlockInfo(
                "overlay_debug_module",
                MemoryBlock(0x1000, DeviceAddress(noc_address=0x0300A000)),
                safe_to_read=True,
                safe_to_write=True,
            ),
            MemoryMapBlockInfo(
                "overlay_smn",
                MemoryBlock(0x8000, DeviceAddress(noc_address=0x03010000)),
                safe_to_read=True,
                safe_to_write=True,
            ),
            # The SMN node's NOC security registers
            MemoryMapBlockInfo(
                "overlay_smn_noc_sec", MemoryBlock(0x1000, DeviceAddress(noc_address=0x03018000)), safe_to_read=True
            ),
            MemoryMapBlockInfo(
                "overlay_bus_error_units", MemoryBlock(0x8000, DeviceAddress(noc_address=0x04000000)), safe_to_read=True
            ),
            MemoryMapBlockInfo(
                "overlay_watchdog_timers", MemoryBlock(0x8000, DeviceAddress(noc_address=0x04008000)), safe_to_read=True
            ),
            MemoryMapBlockInfo(
                "overlay_clint", MemoryBlock(0xC000, DeviceAddress(noc_address=0x04020000)), safe_to_read=True
            ),
            MemoryMapBlockInfo(
                "overlay_plic", MemoryBlock(0x208000, DeviceAddress(noc_address=0x08000000)), safe_to_read=True
            ),
        ]

    def get_register_description(self) -> OverlayRegistersDescription:
        return overlay_registers_description

    @cached_property
    def all_riscs(self) -> list[RiscDebug]:
        return [
            QuasarRocketCoreDebug(self.rocket0, self.register_store),
            QuasarRocketCoreDebug(self.rocket1, self.register_store),
            QuasarRocketCoreDebug(self.rocket2, self.register_store),
            QuasarRocketCoreDebug(self.rocket3, self.register_store),
            QuasarRocketCoreDebug(self.rocket4, self.register_store),
            QuasarRocketCoreDebug(self.rocket5, self.register_store),
            QuasarRocketCoreDebug(self.rocket6, self.register_store),
            QuasarRocketCoreDebug(self.rocket7, self.register_store),
        ]

    def get_default_risc_debug(self) -> RiscDebug:
        return self.get_risc_debug(self.rocket0.risc_name)

    @cache
    def get_risc_debug(self, risc_name: str) -> RiscDebug:
        rocket_infos = [
            self.rocket0,
            self.rocket1,
            self.rocket2,
            self.rocket3,
            self.rocket4,
            self.rocket5,
            self.rocket6,
            self.rocket7,
        ]
        risc_name = risc_name.lower()
        for core in rocket_infos:
            if core.risc_name == risc_name:
                return QuasarRocketCoreDebug(core, self.register_store)
        raise ValueError(f"Rocket core '{risc_name}' not found in overlay block at {self.noc_block.location}")
