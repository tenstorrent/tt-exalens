# SPDX-FileCopyrightText: © 2024 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
from functools import cache, cached_property
from ttexalens.context import Context, NocId
from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device_dump.blackhole import BlackholeDumper
from ttexalens.exceptions import TTException
from ttexalens.hardware.blackhole.arc_block import BlackholeArcBlock
from ttexalens.hardware.blackhole.dram_block import BlackholeDramBlock, BlackholeDramBlockSim
from ttexalens.hardware.blackhole.eth_block import BlackholeEthBlock
from ttexalens.hardware.blackhole.firmware_telemetry import BlackholeFirmwareTelemetry
from ttexalens.hardware.blackhole.functional_worker_registers import tensix_registers_descriptions
from ttexalens.hardware.blackhole.functional_worker_debug_bus_signals import tensix_debug_bus_description
from ttexalens.hardware.blackhole.functional_worker_block import BlackholeFunctionalWorkerBlock
from ttexalens.hardware.blackhole.harvested_worker_block import BlackholeHarvestedWorkerBlock
from ttexalens.hardware.blackhole.harvested_eth_block import BlackholeHarvestedEthBlock
from ttexalens.hardware.blackhole.harvested_dram_block import BlackholeHarvestedDramBlock
from ttexalens.hardware.blackhole.l2cpu_block import BlackholeL2cpuBlock
from ttexalens.hardware.blackhole.pcie_block import BlackholePcieBlock
from ttexalens.hardware.blackhole.router_only_block import BlackholeRouterOnlyBlock
from ttexalens.hardware.blackhole.security_block import BlackholeSecurityBlock
from ttexalens.hardware.noc_block import NocBlock
from ttexalens.hardware.tensix_registers_description import TensixDebugBusDescription
from ttexalens.hardware.blackhole.tensix_data_formats import tensix_data_formats
from ttexalens.pack_unpack_regfile import TensixDataFormat
from ttexalens.hardware.blackhole.tensix_register_description import (
    BlackholeTensixRegisterDescription,
    BlackholeTensixState,
)
from ttexalens.umd_device import UmdDevice
import ttexalens.util as util
from ttexalens.device import TensixInstructions, Device


class BlackholeInstructions(TensixInstructions):
    def __init__(self):
        import ttexalens.hardware.blackhole.tensix_ops as ops

        super().__init__(ops)


#
# Device
#
class BlackholeDevice(Device):
    # Physical location mapping. Physical coordinates are the geografical coordinates on a chip's die.
    DIE_X_TO_NOC_0_X = [0, 1, 16, 2, 15, 3, 14, 4, 13, 5, 12, 6, 11, 7, 10, 8, 9]
    DIE_Y_TO_NOC_0_Y = [0, 1, 11, 2, 10, 3, 9, 4, 8, 5, 7, 6]
    NOC_0_X_TO_DIE_X = util.reverse_mapping_list(DIE_X_TO_NOC_0_X)
    NOC_0_Y_TO_DIE_Y = util.reverse_mapping_list(DIE_Y_TO_NOC_0_Y)

    def __init__(self, id: int, umd_device: UmdDevice, context: Context):
        super().__init__(id, umd_device, context)
        self.instructions = BlackholeInstructions()
        self.available_nocs = [NocId.NOC0, NocId.NOC1]

    def is_blackhole(self) -> bool:
        return True

    @cached_property
    def firmware_telemetry(self) -> BlackholeFirmwareTelemetry:
        return BlackholeFirmwareTelemetry(self)

    def dump(self, path: str) -> None:
        # The dump's tiles write to a host buffer, which only a chip on this machine's PCIe can reach.
        if not self.is_local:
            raise TTException(f"Device {self.id} cannot be dumped: it is reached through another chip, not over PCIe.")
        if self._umd_device.is_simulation:
            raise TTException(f"Device {self.id} cannot be dumped: the dump does not support simulated devices.")
        if not self._context.file_api.is_local():
            raise TTException(f"Device {self.id} cannot be dumped through a tt-exalens server.")
        BlackholeDumper(self).run(path)

    def noc_write_to_locations(
        self,
        locations: list[OnChipCoordinate],
        address: int,
        data: bytes | bytearray | memoryview,
        noc_id: NocId | None = None,
        safe_mode: bool | None = None,
        register_access: bool | None = None,
    ) -> None:
        """
        Writes the same data at the same address on every location, with one multicast when the locations are all the working Tensix tiles.
        """
        # Firmware sets the routers so that a multicast reaches the working Tensix tiles and no other tile
        # (tt-isa-documentation BlackholeA0/NoC/README.md, "Broadcast receivers").
        if len(locations) > 1 and set(locations) == set(self.get_block_locations("functional_workers")):
            if safe_mode if safe_mode is not None else self._context.safe_mode:
                locations[0].noc_block.noc_memory_map.validate_noc_access(
                    locations[0], address, len(data), is_write=True
                )
            self._umd_device.noc_broadcast_write(noc_id if noc_id is not None else self.active_noc, address, data)
        else:
            super().noc_write_to_locations(locations, address, data, noc_id, safe_mode, register_access)

    @cache
    def get_block(self, location: OnChipCoordinate) -> NocBlock:
        block_type = self.get_block_type(location)
        if block_type == "arc":
            return BlackholeArcBlock(location)
        elif block_type == "dram":
            return (
                BlackholeDramBlock(location) if not self._umd_device.is_simulation else BlackholeDramBlockSim(location)
            )
        elif block_type == "harvested_dram":
            return BlackholeHarvestedDramBlock(location)
        elif block_type == "eth":
            return BlackholeEthBlock(location)
        elif block_type == "harvested_eth":
            return BlackholeHarvestedEthBlock(location)
        elif block_type == "functional_workers":
            return BlackholeFunctionalWorkerBlock(location)
        elif block_type == "harvested_workers":
            return BlackholeHarvestedWorkerBlock(location)
        elif block_type == "l2cpu":
            return BlackholeL2cpuBlock(location)
        elif block_type == "pcie":
            return BlackholePcieBlock(location)
        elif block_type == "router_only":
            return BlackholeRouterOnlyBlock(location)
        elif block_type == "security":
            return BlackholeSecurityBlock(location)
        raise ValueError(f"Unsupported block type: {block_type}")

    def get_tensix_registers_description(self) -> BlackholeTensixRegisterDescription:
        return tensix_registers_descriptions

    def get_tensix_debug_bus_description(self) -> TensixDebugBusDescription:
        return tensix_debug_bus_description

    def get_tensix_state_type(self) -> type[BlackholeTensixState]:
        return BlackholeTensixState

    def get_tensix_data_formats(self) -> dict[TensixDataFormat, int]:
        return tensix_data_formats
