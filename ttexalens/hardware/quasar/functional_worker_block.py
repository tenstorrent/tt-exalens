# SPDX-FileCopyrightText: © 2025 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0

from functools import cache, cached_property
from typing import Callable
from ttexalens.context import NocId
from ttexalens.coordinate import OnChipCoordinate
from ttexalens.debug_bus_signal_store import DebugBusSignalStore
from ttexalens.hardware.device_address import DeviceAddress
from ttexalens.hardware.memory_block import MemoryBlock
from ttexalens.hardware.perf_counters import TensixPerfCounters
from ttexalens.hardware.quasar.functional_neo_block import QuasarFunctionalNeoBlock
from ttexalens.hardware.quasar.functional_overlay_block import (
    QuasarFunctionalOverlayBlock,
    get_overlay_register_base_address,
)
from ttexalens.hardware.quasar.functional_overlay_registers import register_map as overlay_register_map
from ttexalens.hardware.quasar.niu_registers import get_niu_register_base_address_callable, niu_register_map
from ttexalens.hardware.quasar.noc_block import QuasarNocBlock
from ttexalens.hardware.quasar.smn_registers import smn_register_map
from ttexalens.hardware.quasar.tensix_debug import QuasarTensixDebug
from ttexalens.hardware.risc_debug import RiscDebug
from ttexalens.memory_map import MemoryMapBlockInfo
from ttexalens.register_store import (
    NocConfigurationRegisterDescription,
    NocControlRegisterDescription,
    NocStatusRegisterDescription,
    RegisterDescription,
    RegisterStore,
)


def get_register_base_address_callable(
    get_noc_register_base_address: Callable[[RegisterDescription], DeviceAddress],
) -> Callable[[RegisterDescription], DeviceAddress]:
    def get_register_base_address(register_description: RegisterDescription) -> DeviceAddress:
        if isinstance(
            register_description,
            (NocControlRegisterDescription, NocConfigurationRegisterDescription, NocStatusRegisterDescription),
        ):
            return get_noc_register_base_address(register_description)
        return get_overlay_register_base_address(register_description)

    return get_register_base_address


# Each NOC's store has the overlay registers, read as in the overlay's store, and the NOC's own
# registers, read through that NOC.
# NOC0: the NIU registers, at TT_NOC_REG_MAP_BASE_ADDR from tt-metal's
# tt_metal/hw/inc/internal/tt-2xx/quasar/noc/tt_tensix_noc_overlay_reg.h.
register_store_noc_initialization = RegisterStore.create_initialization(
    [overlay_register_map, niu_register_map],
    get_register_base_address_callable(
        get_niu_register_base_address_callable(DeviceAddress(noc_address=0x02000000, noc_id=NocId.NOC0))
    ),
)
# SYSTEM_NOC: the registers of the tile's SMN node, in the overlay at 0x03010000.
register_store_smn_initialization = RegisterStore.create_initialization(
    [overlay_register_map, smn_register_map],
    get_register_base_address_callable(lambda _: DeviceAddress(noc_address=0x03010000, noc_id=NocId.SYSTEM_NOC)),
)


class QuasarFunctionalWorkerBlock(QuasarNocBlock):
    def __init__(self, location: OnChipCoordinate):
        super().__init__(location, block_type="functional_workers")

        self.register_store_noc = RegisterStore(register_store_noc_initialization, self.location)
        self.register_store_smn = RegisterStore(register_store_smn_initialization, self.location)

        self.l1 = MemoryBlock(
            size=4 * 1024 * 1024, address=DeviceAddress(private_address=0x00000000, noc_address=0x00000000)
        )
        # NIU registers: 4 command buffers, NOC_CMD_BUF_OFFSET (0x800) apart
        self.noc_regs = MemoryBlock(size=4 * 0x800, address=DeviceAddress(noc_address=0x02000000))

        self.neo0 = QuasarFunctionalNeoBlock(
            noc_block=self,
            neo_id=0,
            neo_base_address=DeviceAddress(private_address=0x00800000, noc_address=0x01800000),
            risc_base_start_address=0x00000000,
        )

        self.neo1 = QuasarFunctionalNeoBlock(
            noc_block=self,
            neo_id=1,
            neo_base_address=DeviceAddress(private_address=0x00800000, noc_address=0x01810000),
            risc_base_start_address=0x00010000,
        )

        self.neo2 = QuasarFunctionalNeoBlock(
            noc_block=self,
            neo_id=2,
            neo_base_address=DeviceAddress(private_address=0x00800000, noc_address=0x01820000),
            risc_base_start_address=0x00020000,
        )

        self.neo3 = QuasarFunctionalNeoBlock(
            noc_block=self,
            neo_id=3,
            neo_base_address=DeviceAddress(private_address=0x00800000, noc_address=0x01830000),
            risc_base_start_address=0x00030000,
        )

        self.neos = [self.neo0, self.neo1, self.neo2, self.neo3]

        self.overlay = QuasarFunctionalOverlayBlock(noc_block=self)

        self.noc_memory_map.initialize_blocks(
            [MemoryMapBlockInfo("l1", self.l1, safe_to_write=True), MemoryMapBlockInfo("noc_regs", self.noc_regs)]
            + [memory for neo in self.neos for memory in neo.noc_memory_list]
            + self.overlay.noc_memory_list
        )

    @property
    def neo_ids(self) -> list[int]:
        return [neo.neo_id for neo in self.neos]

    def get_sub_block(self, neo_id: int | None) -> QuasarFunctionalNeoBlock | QuasarFunctionalOverlayBlock | None:
        if neo_id is None:
            return self.overlay
        for neo in self.neos:
            if neo.neo_id == neo_id:
                return neo
        return None

    def get_debug_bus(self, neo_id: int | None = None) -> DebugBusSignalStore | None:
        neo = self.get_sub_block(neo_id)
        if neo is not None and isinstance(neo, QuasarFunctionalNeoBlock):
            return neo.debug_bus
        return super().get_debug_bus(neo_id)

    def get_perf_counters(self, neo_id: int | None = None) -> TensixPerfCounters | None:
        neo = self.get_sub_block(neo_id)
        if neo is not None and isinstance(neo, QuasarFunctionalNeoBlock):
            return neo.perf_counters
        return super().get_perf_counters(neo_id)

    @property
    def tensix_thread_count(self) -> int:
        return 4

    @cache
    def get_tensix_debug(self, neo_id: int | None = None) -> QuasarTensixDebug | None:
        neo = self.get_sub_block(neo_id)
        if neo is not None and isinstance(neo, QuasarFunctionalNeoBlock):
            return neo.tensix_debug
        return None

    def get_register_store(self, noc_id: NocId | None = None, neo_id: int | None = None) -> RegisterStore:
        """
        Registers of NEO neo_id. Without neo_id: the overlay registers, plus, if noc_id is given, that NOC's own
        registers: the NIU's for NOC0, the SMN node's for SYSTEM_NOC.
        """
        if neo_id is None and noc_id is not None:
            return super().get_register_store(noc_id)
        sub_block = self.get_sub_block(neo_id)
        if sub_block is not None:
            return sub_block.register_store
        return super().get_register_store(noc_id, neo_id)

    @cached_property
    def all_riscs(self) -> list[RiscDebug]:
        riscs = [risc for neo in self.neos for risc in neo.all_riscs]
        riscs.extend(self.overlay.all_riscs)
        return riscs

    @cache
    def get_default_risc_debug(self, neo_id: int | None = None) -> RiscDebug:
        neo = self.get_sub_block(neo_id)
        if neo is not None:
            return neo.get_default_risc_debug()
        raise ValueError(f"Default RISC debug [neo: {neo_id}] is not supported in Quasar functional worker block.")

    @cache
    def get_risc_debug(self, risc_name: str, neo_id: int | None = None) -> RiscDebug:
        neo = self.get_sub_block(neo_id)
        if neo is not None:
            return neo.get_risc_debug(risc_name)
        raise ValueError(
            f"RISC debug for {risc_name} [neo: {neo_id}] is not supported in Quasar functional worker block."
        )
