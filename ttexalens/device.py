# SPDX-FileCopyrightText: © 2024 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations
from abc import abstractmethod
from dataclasses import dataclass
import datetime
from functools import cache, cached_property
import traceback
import tt_umd
from typing import Callable, Iterable, Sequence, TypeVar

from tabulate import tabulate
from ttexalens.context import Context, NocId
from ttexalens.coordinate import OnChipCoordinate
from ttexalens.exceptions import CoordinateTranslationError, UnsafeAccessException
from ttexalens.firmware_telemetry import FirmwareTelemetry
from ttexalens.hardware.arc_block import ArcBlock
from ttexalens.hardware.noc_block import NocBlock
from ttexalens.hardware.risc_debug import RiscDebug
from ttexalens.pack_unpack_regfile import TensixDataFormat
from ttexalens.hardware.tensix_registers_description import (
    TensixDebugBusDescription,
    TensixRegisterDescription,
    TensixState,
)
from ttexalens.umd_device import UmdDevice, TimeoutDeviceRegisterError
from ttexalens import util as util

T = TypeVar("T")


class TensixInstructions:
    # These TT_OP_* declarations are stubs only — the real implementations are bound
    # dynamically in __init__ by copying from a per-arch ops module via setattr.
    # They exist so static type-checkers know the attribute names and return type.
    def __init__(self, ops):
        for func_name in dir(ops):
            func = getattr(ops, func_name)
            if callable(func):
                static_method = staticmethod(func)
                setattr(self.__class__, func_name, static_method)

    @staticmethod
    def TT_OP_SFPLOAD(lreg_ind, instr_mod0, sfpu_addr_mode, dest_reg_addr) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_STALLWAIT(stall_res, wait_res) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_MOVDBGA2D(dest_32b_lo, src, addr_mode, instr_mod, dst) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_SFPSTORE(lreg_ind, instr_mod0, sfpu_addr_mode, dest_reg_addr) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_SETRWC(clear_ab_vld, rwc_cr, rwc_d, rwc_b, rwc_a, BitMask) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_ZEROACC(clear_mode, AddrMode, dst) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_SFPSHFT(Imm12, VC, VD, Mod1) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_INCRWC(cr, DstInc, SrcBInc, SrcAInc) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_SETDVALID(setvalid) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_CLEARDVALID(cleardvalid, reset) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_SHIFTXB(addr_mode, rot_shift, shift_row) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_SETC16(setc16_reg, setc16_value) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_SETDMAREG(Payload_SigSelSize, Payload_SigSel, SetSignalsMode, RegIndex16b) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_STOREIND(MemHierSel, SizeSel, RegSizeSel, OffsetIndex, AutoIncSpec, DataRegIndex, AddrRegIndex) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_SEMINIT(max_value, init_value, sem_sel) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_SEMPOST(sem_sel) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_SEMGET(sem_sel) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_SEMWAIT(stall_res, sem_sel, wait_sem_cond) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_ELWADD(clear_dvalid, dest_accum_en, instr_mod19, addr_mode, dst) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_SFPLOADI(lreg_ind, instr_mod0, imm16) -> int:
        raise NotImplementedError

    @staticmethod
    def TT_OP_UNPACR_NOP(*args) -> int:
        # Blackhole and Wormhole encode UNPACR_NOP with different operands.
        raise NotImplementedError

    @staticmethod
    def TT_OP_PACR(*args) -> int:
        # Blackhole and Wormhole encode PACR with different operands.
        raise NotImplementedError


#
# Device class: generic API for talking to specific devices. This class is the parent of specific
# device classes (e.g. WormholeDevice, BlackholeDevice). The create class method is used to create
# a specific device.
#
class Device:
    instructions: TensixInstructions
    DIE_X_TO_NOC_0_X: list[int] = []
    DIE_Y_TO_NOC_0_Y: list[int] = []
    NOC_0_X_TO_DIE_X: list[int] = []
    NOC_0_Y_TO_DIE_Y: list[int] = []

    # NOCs available on this device, in failover order; defined by each architecture-specific device class
    available_nocs: list[NocId]

    # NOC reg type
    class RegType:
        Cmd = 0
        Config = 1
        Status = 2

    @cached_property
    def debuggable_cores(self):
        block_types_with_cores = ["functional_workers", "eth", "dram"]
        cores: list[RiscDebug] = []
        for block_type in block_types_with_cores:
            for noc_block in self.get_blocks(block_type):
                cores.extend(noc_block.debuggable_riscs)
        return cores

    def is_wormhole(self) -> bool:
        return False

    def is_blackhole(self) -> bool:
        return False

    def is_quasar(self) -> bool:
        return False

    # Class method to create a Device object given device architecture
    @staticmethod
    def create(device_id: int, context: Context):
        umd_device = context.umd_api.get_device(device_id)
        arch = umd_device.arch
        match arch:
            case tt_umd.ARCH.WORMHOLE_B0:
                from ttexalens.hardware.wormhole.device import WormholeDevice

                return WormholeDevice(device_id, umd_device, context)

            case tt_umd.ARCH.BLACKHOLE:
                from ttexalens.hardware.blackhole.device import BlackholeDevice

                return BlackholeDevice(device_id, umd_device, context)

            case tt_umd.ARCH.QUASAR:
                from ttexalens.hardware.quasar.device import QuasarDevice

                return QuasarDevice(device_id, umd_device, context)

            case _:
                raise RuntimeError(f"Architecture {arch} is not supported")

    def __init__(self, id: int, umd_device: UmdDevice, context: Context):
        self.id: int = id
        self.unique_id = umd_device.unique_id
        self._arch = umd_device.arch
        self._context = context
        self._umd_device = umd_device
        self._soc_descriptor = umd_device.soc_descriptor
        self.is_local = umd_device.is_mmio_capable
        self._init_coordinate_systems()

        self.active_noc: NocId = context.noc_id

        self.on_noc_switch: Callable[[], None] | None = None  # callback that is called when NOC is switched

    def switch_noc(self, noc_id: NocId):
        assert noc_id in self.available_nocs, f"{noc_id.name} is not available on this device {self.available_nocs}"
        self.active_noc = noc_id
        if self.on_noc_switch is not None:
            self.on_noc_switch()

    def _with_noc_failover(self, noc_operation: Callable[[NocId], T], noc_id: NocId | None = None) -> T:
        if noc_id is not None or not self._context.noc_failover:
            selected_noc = noc_id if noc_id is not None else self.active_noc
            return noc_operation(selected_noc)

        start_noc = self.active_noc
        start_index = self.available_nocs.index(start_noc)
        num_nocs = len(self.available_nocs)

        offset = 0
        while True:
            current_noc = self.available_nocs[(start_index + offset) % num_nocs]
            try:
                result = noc_operation(current_noc)
                if current_noc != start_noc:
                    self.active_noc = current_noc
                    if self.on_noc_switch:
                        self.on_noc_switch()
                return result
            except TimeoutDeviceRegisterError as e:
                next_noc = self.available_nocs[(start_index + offset + 1) % num_nocs]
                if next_noc == start_noc:
                    util.ERROR(f"Device {self.id}: All NOCs hung. Raising exception: {e}")
                    raise  # Exhausted all NOCs, raise Timeout

                util.WARN(
                    f"Device {self.id}: {current_noc.name} hung, switching over to {next_noc.name}: Exception: {e}"
                )
                offset += 1

    @property
    def ip_variant(self) -> tt_umd.IpVariant | None:
        return self._umd_device.ip_variant

    @property
    def board_type(self) -> tt_umd.BoardType:
        return self._context.cluster_descriptor.get_board_type(self.id)

    @cached_property
    def local_device(self) -> Device:
        if self.is_local:
            return self
        local_tt_device = self._umd_device.get_local_tt_device()
        for device in self._context.devices.values():
            if device.is_local and device._umd_device.get_local_tt_device() == local_tt_device:
                return device
        raise RuntimeError("Local device not found in context devices")

    @cached_property
    def firmware_version(self) -> util.FirmwareVersion:
        def noc_operation(noc_id: NocId) -> util.FirmwareVersion:
            fw = self._umd_device.get_firmware_version(noc_id)
            return util.FirmwareVersion(fw.major, fw.minor, fw.patch)

        return self._with_noc_failover(noc_operation)

    # Get all remote devices that are connected to this local device
    @cached_property
    def remote_devices(self) -> list[Device]:
        assert self.is_local, "Only local devices can get remote devices"
        return [
            device for device in self._context.devices.values() if not device.is_local and device.local_device == self
        ]

    def _validate_noc_access_is_safe(
        self, location: OnChipCoordinate, addr: int, num_bytes: int, is_write: bool = False
    ) -> None:
        """
        Validates that a NOC read or write operation is safe by checking if the address range is within known and accessible memory blocks.

        Args:
            location (OnChipCoordinate): OnChipCoordinate object representing the location on chip.
            addr (int): Memory address to read from.
            num_bytes (int): Number of bytes to read.
            is_write (bool, optional): Whether the access is a write operation. Defaults to False which means a read operation.
        """

        noc_block = location.noc_block
        noc_memory_map = noc_block.noc_memory_map

        bytes_checked = 0
        while bytes_checked < num_bytes:
            curr_addr = addr + bytes_checked
            memory_block_info = noc_memory_map.find_by_noc_address(curr_addr)
            if not memory_block_info:
                raise UnsafeAccessException(location, addr, num_bytes, curr_addr, is_write=is_write)
            assert (
                memory_block_info.memory_block.address.noc_address is not None
            ), "Memory block found by NoC address must have a NoC address."

            if not memory_block_info.is_accessible:
                raise UnsafeAccessException(location, addr, num_bytes, curr_addr, is_write=is_write)

            memory_block_end = memory_block_info.memory_block.address.noc_address + memory_block_info.memory_block.size
            assert memory_block_end > curr_addr, "Memory block end must be greater than current address."

            access_size = min(num_bytes - bytes_checked, memory_block_end - curr_addr)

            if is_write:
                safe_to_access = memory_block_info.is_safe_to_write(curr_addr, access_size)
            else:
                safe_to_access = memory_block_info.is_safe_to_read(curr_addr, access_size)

            if not safe_to_access:
                if self.is_blackhole() and "data_private_memory" in memory_block_info.name:
                    raise UnsafeAccessException(
                        location,
                        addr,
                        num_bytes,
                        curr_addr,
                        is_write=is_write,
                        reason="Risc data private memory is marked unsafe due to potential blackhole hardware bug, see tt-exalens:#907/#908.",
                    )
                else:
                    raise UnsafeAccessException(location, addr, num_bytes, curr_addr, is_write=is_write)

            bytes_checked += access_size

    def _is_register_access(self, location: OnChipCoordinate, address: int, num_bytes: int) -> bool:
        """
        Returns True unless the whole access lies in L1 or DRAM.

        Used to switch NOC read/write from bulk to 4 byte read/writes which is required for registers.
        """
        try:
            noc_memory_map = location.noc_block.noc_memory_map
        except Exception:
            # If we do not have memory map we go the safe route and assume we are accessing a register
            return True
        memory_block_info = noc_memory_map.find_by_noc_address(address)
        if memory_block_info is None or memory_block_info.name not in ("l1", "dram_bank"):
            return True
        return not memory_block_info.memory_block.contains_noc_address(address + num_bytes - 1)

    def noc_read(
        self,
        location: OnChipCoordinate,
        address: int,
        buffer: bytearray | memoryview,
        noc_id: NocId | None = None,
        dma_threshold: int | None = None,
        safe_mode: bool | None = None,
        register_access: bool | None = None,
    ) -> None:
        noc_x, noc_y = location._noc0_coord

        if dma_threshold is None:
            dma_threshold = self._context.dma_read_threshold
        if safe_mode is None:
            safe_mode = self._context.safe_mode

        if safe_mode:
            self._validate_noc_access_is_safe(location, address, len(buffer), is_write=False)
        if register_access is None:
            register_access = self._is_register_access(location, address, len(buffer))

        def noc_operation(noc_id: NocId) -> None:
            self._umd_device.noc_read(
                noc_id, noc_x, noc_y, address, buffer, dma_threshold, register_access=register_access
            )

        self._with_noc_failover(noc_operation, noc_id)

    def noc_read32(
        self,
        location: OnChipCoordinate,
        address: int,
        noc_id: NocId | None = None,
        safe_mode: bool | None = None,
        register_access: bool | None = None,
    ) -> int:
        buffer = bytearray(4)
        self.noc_read(location, address, buffer, noc_id, safe_mode=safe_mode, register_access=register_access)
        return int.from_bytes(buffer, byteorder="little")

    def noc_write(
        self,
        location: OnChipCoordinate,
        address: int,
        data: bytes | bytearray | memoryview,
        noc_id: NocId | None = None,
        dma_threshold: int | None = None,
        safe_mode: bool | None = None,
        register_access: bool | None = None,
    ):
        noc_x, noc_y = location._noc0_coord

        if dma_threshold is None:
            dma_threshold = self._context.dma_write_threshold
        if safe_mode is None:
            safe_mode = self._context.safe_mode

        if safe_mode:
            self._validate_noc_access_is_safe(location, address, len(data), is_write=True)
        if register_access is None:
            register_access = self._is_register_access(location, address, len(data))

        def noc_operation(noc_id: NocId) -> None:
            self._umd_device.noc_write(
                noc_id, noc_x, noc_y, address, data, dma_threshold, register_access=register_access
            )

        self._with_noc_failover(noc_operation, noc_id)

    def noc_write32(
        self,
        location: OnChipCoordinate,
        address: int,
        data: int,
        noc_id: NocId | None = None,
        safe_mode: bool | None = None,
        register_access: bool | None = None,
    ):
        self.noc_write(
            location,
            address,
            data.to_bytes(4, byteorder="little"),
            noc_id,
            safe_mode=safe_mode,
            register_access=register_access,
        )

    def bar0_read32(self, address: int) -> int:
        return self._umd_device.bar0_read32(address)

    def bar0_write32(self, address: int, data: int):
        return self._umd_device.bar0_write32(address, data)

    def bar0_read(self, address: int, buffer: bytearray | memoryview) -> None:
        """Reads len(buffer) bytes from PCI address using aligned 4-byte reads."""
        util.read_bytes_by_words(address, buffer, self.bar0_read32)

    def bar0_write(self, address: int, data: bytes | bytearray | memoryview) -> None:
        """
        Writes data to PCI address using aligned 4-byte writes.
        Words only partially covered by data are read, patched and written back.
        """
        util.write_bytes_by_words(address, data, self.bar0_read32, self.bar0_write32)

    def arc_msg(
        self,
        noc_id: NocId | None,
        msg_code: int,
        wait_for_done: bool,
        args: Sequence[int],
        timeout: datetime.timedelta | float,
    ):
        if noc_id is None:
            noc_id = self.active_noc
        return self._umd_device.arc_msg(noc_id, msg_code, wait_for_done=wait_for_done, args=args, timeout=timeout)

    def _with_firmware_telemetry_noc(self, noc_id: NocId | None, operation: Callable[[NocId], T]) -> T:
        def noc_operation(noc_id: NocId) -> T:
            # TODO #1102: Firmware telemetry must be read over the NOC selected at initialization
            init_noc_id = self._context.init_noc_id
            if noc_id != init_noc_id:
                util.WARN(
                    f"Due to #1102, reading arc telemetry entries only works with the NOC selected at "
                    f"initialization. Using {init_noc_id} instead of {noc_id}."
                )
                noc_id = init_noc_id
            return operation(noc_id)

        if noc_id is None:
            noc_id = self.active_noc
        return self._with_noc_failover(noc_operation, noc_id)

    def is_firmware_telemetry_entry_available(self, noc_id: NocId | None, telemetry_tag: int) -> bool:
        return self._with_firmware_telemetry_noc(
            noc_id, lambda noc_id: self._umd_device.is_firmware_telemetry_entry_available(noc_id, telemetry_tag)
        )

    def read_firmware_telemetry_entry(self, noc_id: NocId | None, telemetry_tag: int) -> int:
        return self._with_firmware_telemetry_noc(
            noc_id, lambda noc_id: self._umd_device.read_firmware_telemetry_entry(noc_id, telemetry_tag)
        )

    def get_remote_transfer_eth_core(self) -> tuple[int, int] | None:
        return self._umd_device.get_remote_transfer_eth_core()

    # Coordinate conversion functions (see coordinate.py for description of coordinate systems)
    def __noc_to_die(self, noc_loc, noc_id=0):
        noc_x, noc_y = noc_loc
        assert noc_id == 0
        return (self.NOC_0_X_TO_DIE_X[noc_x], self.NOC_0_Y_TO_DIE_Y[noc_y])

    def _init_coordinate_systems(self):
        # Fill in coordinates for each block type
        self._noc0_to_block_type: dict[tuple[int, int], str] = {}
        for block_type, locations in self._block_locations.items():
            for loc in locations:
                self._noc0_to_block_type[loc._noc0_coord] = block_type

        # Fill in coordinate maps from UMD coordinate manager
        self._from_noc0: dict[tuple[tuple[int, int], str], tuple[tuple[int, int], str]] = {}
        self._to_noc0: dict[tuple[tuple[int, int], str, str], tuple[int, int]] = {}
        umd_supported_coordinates = ["noc1", "logical", "translated"]
        unique_coordinates = ["noc1", "translated"]
        for noc0_location, block_type in self._noc0_to_block_type.items():
            core_type = self.block_types[block_type].core_type
            for coord_system in umd_supported_coordinates:
                try:
                    converted_location = self._umd_device.convert_from_noc0(
                        noc0_location[0], noc0_location[1], core_type, coord_system
                    )
                    self._from_noc0[(noc0_location, coord_system)] = (converted_location, core_type)
                    self._to_noc0[(converted_location, coord_system, core_type)] = noc0_location
                    if coord_system in unique_coordinates:
                        self._to_noc0[(converted_location, coord_system, "any")] = noc0_location
                except Exception:
                    if util.DEBUG_ENABLED:
                        util.DEBUG(
                            f"Could not convert noc0 {noc0_location} to {coord_system}/{core_type}:\n{traceback.format_exc()}"
                        )

            # Add coordinate systems that UMD does not support

            # Add die
            die_location = self.__noc_to_die(noc0_location)
            self._from_noc0[(noc0_location, "die")] = (die_location, core_type)
            self._to_noc0[(die_location, "die", core_type)] = noc0_location
            self._to_noc0[(die_location, "die", "any")] = noc0_location

    def to_noc0(self, coord_tuple: tuple[int, int], coord_system: str, core_type: str = "any") -> tuple[int, int]:
        try:
            return self._to_noc0[(coord_tuple, coord_system, core_type)]
        except KeyError as e:
            raise CoordinateTranslationError(
                f"to_noc0(coord_tuple={coord_tuple}, coord_system={coord_system}, core_type={core_type})"
            ) from e

    def from_noc0(self, noc0_tuple: tuple[int, int], coord_system: str) -> tuple[tuple[int, int], str]:
        try:
            return self._from_noc0[(noc0_tuple, coord_system)]
        except KeyError:
            try:
                # Try to recover using UMD API
                converted_location = self._umd_device.convert_from_noc0(
                    noc0_tuple[0], noc0_tuple[1], "router_only", coord_system
                )
                return (converted_location, "router_only")
            except Exception as e:
                raise CoordinateTranslationError(
                    f"from_noc0(noc0_tuple={noc0_tuple}, coord_system={coord_system})"
                ) from e

    def is_translated_coordinate(self, x: int, y: int) -> bool:
        # Base class doesn't know if it is translated coordinate, but specialized classes do
        return False

    @abstractmethod
    @cache
    def get_block(self, location: OnChipCoordinate) -> NocBlock:
        """
        Returns the NOC block at the given location
        """
        pass

    @cache
    def get_blocks(self, block_type: str = "functional_workers") -> list[NocBlock]:
        """
        Returns all blocks of a given type
        """
        blocks: list[NocBlock] = []
        for location in self.get_block_locations(block_type):
            blocks.append(self.get_block(location))
        return blocks

    @cached_property
    def firmware_telemetry(self) -> FirmwareTelemetry:
        return FirmwareTelemetry(self)

    @cached_property
    def arc_block(self) -> ArcBlock:
        arc_blocks = self.get_blocks(block_type="arc")

        assert len(arc_blocks) == 1, "Expected a single ARC block"
        assert isinstance(arc_blocks[0], ArcBlock), "Expected a single ARC block"

        return arc_blocks[0]

    @cached_property
    def active_eth_block_locations(self) -> list[OnChipCoordinate]:
        active_channels: list[int] = []
        for _, channels in self._context.cluster_descriptor.get_ethernet_connections().items():
            for _, dest in channels.items():
                dest_chip, dest_chan = dest
                if dest_chip == self.id:
                    active_channels.append(dest_chan)
        return [self.get_block_locations(block_type="eth")[chan] for chan in active_channels]

    @cached_property
    def idle_eth_block_locations(self) -> list[OnChipCoordinate]:
        idle_block_locations = []
        for location in self.get_block_locations(block_type="eth"):
            if not location in self.active_eth_block_locations:
                idle_block_locations.append(location)

        return idle_block_locations

    @cached_property
    def active_eth_blocks(self) -> list[NocBlock]:
        return [self.get_block(location) for location in self.active_eth_block_locations]

    @cached_property
    def idle_eth_blocks(self) -> list[NocBlock]:
        return [self.get_block(location) for location in self.idle_eth_block_locations]

    @abstractmethod
    def get_tensix_registers_description(self) -> TensixRegisterDescription:
        pass

    @abstractmethod
    def get_tensix_debug_bus_description(self) -> TensixDebugBusDescription:
        pass

    @abstractmethod
    def get_tensix_state_type(self) -> type[TensixState]:
        pass

    @abstractmethod
    def get_tensix_data_formats(self) -> dict[TensixDataFormat, int]:
        pass

    def get_block_locations(self, block_type="functional_workers") -> list[OnChipCoordinate]:
        """
        Returns locations of all blocks of a given type
        """
        return self._block_locations[block_type]

    @cached_property
    def _block_locations(self) -> dict[str, list[OnChipCoordinate]]:
        """
        Returns locations of all blocks as dictionary of tuples (unchanged coordinates from YAML)
        """
        result: dict[str, list[OnChipCoordinate]] = {}
        for block_name, block_type in self.block_types.items():
            locs = []
            core_type = tt_umd.CoreType[block_type.core_type.upper()]
            if block_type.core_harvesting:
                core_coords = self._soc_descriptor.get_harvested_cores(core_type, tt_umd.CoordSystem.NOC0)
            else:
                core_coords = self._soc_descriptor.get_cores(core_type, tt_umd.CoordSystem.NOC0)

            for core_coord in core_coords:
                locs.append(OnChipCoordinate(core_coord.x, core_coord.y, "noc0", self, block_type.core_type))
            result[block_name] = locs
        return result

    @dataclass
    class BlockType:
        symbol: str
        desc: str
        core_type: str
        core_harvesting: bool
        color: str

    block_types = {
        "functional_workers": BlockType(
            symbol=".", desc="Functional worker", core_type="tensix", core_harvesting=False, color=util.CLR_GREEN
        ),
        "eth": BlockType(symbol="E", desc="Ethernet", core_type="eth", core_harvesting=False, color=util.CLR_YELLOW),
        "harvested_eth": BlockType(
            symbol="e", desc="Harvested Ethernet", core_type="eth", core_harvesting=True, color=util.CLR_RED
        ),
        "arc": BlockType(symbol="A", desc="ARC", core_type="arc", core_harvesting=False, color=util.CLR_GREY),
        "dram": BlockType(symbol="D", desc="DRAM", core_type="dram", core_harvesting=False, color=util.CLR_TEAL),
        "harvested_dram": BlockType(
            symbol="d", desc="Harvested DRAM", core_type="dram", core_harvesting=True, color=util.CLR_RED
        ),
        "pcie": BlockType(symbol="P", desc="PCIE", core_type="pcie", core_harvesting=False, color=util.CLR_GREY),
        "router_only": BlockType(
            symbol=" ", desc="Router only", core_type="router_only", core_harvesting=False, color=util.CLR_GREY
        ),
        "harvested_workers": BlockType(
            symbol="-", desc="Harvested", core_type="tensix", core_harvesting=True, color=util.CLR_RED
        ),
        "security": BlockType(
            symbol="S", desc="Security", core_type="security", core_harvesting=False, color=util.CLR_GREY
        ),
        "l2cpu": BlockType(symbol="C", desc="L2CPU", core_type="l2cpu", core_harvesting=False, color=util.CLR_GREY),
    }

    core_types = {v.core_type for v in block_types.values()}

    def get_block_type(self, loc: OnChipCoordinate) -> str:
        """
        Returns the type of block at the given location
        """
        return self._noc0_to_block_type[loc._noc0_coord]

    # Returns a string representation of the device. When printed, the string will
    # show the device blocks ascii graphically. It will emphasize blocks with locations given by emphasize_loc_list
    # See coordinate.py for valid values of axis_coordinates
    def render(self, axis_coordinate="die", cell_renderer=None, legend=None):
        rows: list[list[str]] = []

        # Retrieve all block locations
        all_block_locs = dict()
        hor_axis = OnChipCoordinate.horizontal_axis(axis_coordinate)
        ver_axis = OnChipCoordinate.vertical_axis(axis_coordinate)

        # Compute extents(range) of all coordinates in the UI
        ui_hor_range = (9999, -1)
        ui_ver_range = (9999, -1)
        for bt in self.block_types:
            b_locs = self.get_block_locations(block_type=bt)
            for loc in b_locs:
                try:
                    grid_loc = loc.to(axis_coordinate)
                    ui_hor = grid_loc[hor_axis]
                    ui_hor_range = (
                        min(ui_hor_range[0], ui_hor),
                        max(ui_hor_range[1], ui_hor),
                    )
                    ui_ver = grid_loc[ver_axis]
                    ui_ver_range = (
                        min(ui_ver_range[0], ui_ver),
                        max(ui_ver_range[1], ui_ver),
                    )
                    all_block_locs[(ui_hor, ui_ver)] = loc
                except Exception:
                    if util.DEBUG_ENABLED:
                        util.DEBUG(f"Could not compute grid location for display:\n{traceback.format_exc()}")

        screen_row_y = 0
        C = util.CLR_INFO
        E = util.CLR_END

        def append_horizontal_axis_labels(rows, ui_hor_range):
            row = [""] + [
                f"{C}%02d{E}" % i for i in range(ui_hor_range[0], ui_hor_range[1] + 1)
            ]  # This adds the X-axis labels
            rows.append(row)

        ver_range: Iterable[int]
        if OnChipCoordinate.vertical_axis_increasing_up(axis_coordinate):
            ver_range = reversed(range(ui_ver_range[0], ui_ver_range[1] + 1))
        else:
            ver_range = range(ui_ver_range[0], ui_ver_range[1] + 1)
            append_horizontal_axis_labels(rows, ui_hor_range)

        for ui_ver in ver_range:
            row = [f"{C}%02d{E}" % ui_ver]  # This adds the Y-axis label
            # 1. Add graphics
            for ui_hor in range(ui_hor_range[0], ui_hor_range[1] + 1):
                render_str = ""
                if (ui_hor, ui_ver) in all_block_locs:
                    if cell_renderer == None:
                        render_str = all_block_locs[(ui_hor, ui_ver)].to_str("logical")
                    else:
                        try:
                            render_str = cell_renderer(all_block_locs[(ui_hor, ui_ver)])
                        except TimeoutDeviceRegisterError:
                            raise
                row.append(render_str)

            # 2. Add legend
            legend_y = screen_row_y
            if legend and legend_y < len(legend):
                row = row + [util.CLR_INFO + "    " + legend[legend_y] + util.CLR_END]

            rows.append(row)
            screen_row_y += 1

        if OnChipCoordinate.vertical_axis_increasing_up(axis_coordinate):
            append_horizontal_axis_labels(rows, ui_hor_range)

        table_str = tabulate(rows, tablefmt="plain", disable_numparse=True)
        return table_str

    # User friendly string representation of the device
    def __str__(self):
        return self.render()

    # Detailed string representation of the device
    def __repr__(self):
        return f"ID: {self.id}, Arch: {self._arch}"


# end of class Device
