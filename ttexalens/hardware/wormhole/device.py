# SPDX-FileCopyrightText: © 2024 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
from functools import cache, cached_property
from ttexalens.context import Context, NocId
from ttexalens.coordinate import OnChipCoordinate
from ttexalens.hardware.noc_block import NocBlock
from ttexalens.hardware.tensix_registers_description import TensixDebugBusDescription
from ttexalens.hardware.wormhole.tensix_data_formats import tensix_data_formats
from ttexalens.pack_unpack_regfile import TensixDataFormat
from ttexalens.hardware.wormhole.tensix_register_description import (
    WormholeTensixRegisterDescription,
    WormholeTensixState,
)
from ttexalens.hardware.wormhole.arc_block import WormholeArcBlock
from ttexalens.hardware.wormhole.dram_block import WormholeDramBlock
from ttexalens.hardware.wormhole.eth_block import WormholeEthBlock
from ttexalens.hardware.wormhole.firmware_telemetry import WormholeFirmwareTelemetry
from ttexalens.hardware.wormhole.functional_worker_debug_bus_signals import tensix_debug_bus_description
from ttexalens.hardware.wormhole.functional_worker_registers import tensix_registers_descriptions
from ttexalens.hardware.wormhole.functional_worker_block import WormholeFunctionalWorkerBlock
from ttexalens.hardware.wormhole.harvested_worker_block import WormholeHarvestedWorkerBlock
from ttexalens.hardware.wormhole.pcie_block import WormholePcieBlock
from ttexalens.hardware.wormhole.router_only_block import WormholeRouterOnlyBlock
from ttexalens.umd_device import UmdDevice
import ttexalens.util as util
from ttexalens.device import TensixInstructions, Device


class WormholeInstructions(TensixInstructions):
    def __init__(self):
        import ttexalens.hardware.wormhole.tensix_ops as ops

        super().__init__(ops)


#
# Device
#
class WormholeDevice(Device):
    # Physical location mapping. Physical coordinates are the geografical coordinates on a chip's die.
    DIE_X_TO_NOC_0_X = [0, 9, 1, 8, 2, 7, 3, 6, 4, 5]
    DIE_Y_TO_NOC_0_Y = [0, 11, 1, 10, 2, 9, 3, 8, 4, 7, 5, 6]
    NOC_0_X_TO_DIE_X = util.reverse_mapping_list(DIE_X_TO_NOC_0_X)
    NOC_0_Y_TO_DIE_Y = util.reverse_mapping_list(DIE_Y_TO_NOC_0_Y)

    def __init__(self, id: int, umd_device: UmdDevice, context: Context):
        super().__init__(id, umd_device, context)
        self.instructions = WormholeInstructions()
        self.available_nocs = [NocId.NOC0, NocId.NOC1]

    def is_translated_coordinate(self, x: int, y: int) -> bool:
        return x >= 16 and y >= 16

    def is_wormhole(self) -> bool:
        return True

    @cached_property
    def firmware_telemetry(self) -> WormholeFirmwareTelemetry:
        return WormholeFirmwareTelemetry(self)

    @cache
    def get_block(self, location: OnChipCoordinate) -> NocBlock:
        block_type = self.get_block_type(location)
        if block_type == "arc":
            return WormholeArcBlock(location)
        elif block_type == "dram":
            return WormholeDramBlock(location)
        elif block_type == "eth":
            return WormholeEthBlock(location)
        elif block_type == "functional_workers":
            return WormholeFunctionalWorkerBlock(location)
        elif block_type == "harvested_workers":
            return WormholeHarvestedWorkerBlock(location)
        elif block_type == "pcie":
            return WormholePcieBlock(location)
        elif block_type == "router_only":
            return WormholeRouterOnlyBlock(location)
        raise ValueError(f"Unsupported block type: {block_type}")

    def get_tensix_registers_description(self) -> WormholeTensixRegisterDescription:
        return tensix_registers_descriptions

    def get_tensix_debug_bus_description(self) -> TensixDebugBusDescription:
        return tensix_debug_bus_description

    def get_tensix_state_type(self) -> type[WormholeTensixState]:
        return WormholeTensixState

    def get_tensix_data_formats(self) -> dict[TensixDataFormat, int]:
        return tensix_data_formats


# end of class WormholeDevice
