# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from typing import TYPE_CHECKING

from ttexalens.context import NocId
from ttexalens.device_dump.blackhole.niu_requests import BlackholeNiuRequests
from ttexalens.device_dump.blackhole.program_entry_interrupt import ProgramEntryInterrupt
from ttexalens.device_dump.dump import CaptureStatus
from ttexalens.device_dump.dumper import DeviceDumper, TensixL1Layout
from ttexalens.device_dump.utils import wait_until
from ttexalens.exceptions import TTException

if TYPE_CHECKING:
    from ttexalens.device import Device

# The L1 of a Tensix tile that the dump overwrites:
#
#   address    size       what                                     written
#   0x7C0      0x3C       variables of the five state programs     before the tile's L1 is captured
#   0x80000    0xF0000    scratch: the debug bus samples, then     after
#                         what the helper core collects
#   0x170000   0x8E00     the five state programs: each its code,  the code before, the rest after
#                         then what the core stores
#   0x178E00   to the end the helper core's programs               after
#
# What is written before the capture is read first and put back into the captured L1.
TENSIX_L1_LAYOUT = TensixL1Layout(variables_address=0x7C0, scratch_address=0x80000, programs_address=0x170000)

# The software interrupt that sends the ncriscs to their state program.
NCRISC_INTERRUPT_NUMBER = 31
# Seconds the ncriscs get to take their interrupt.
INTERRUPT_TIMEOUT = 0.1

# The CSRs that a debug-hardware flush resets, measured on bh-50 (tt-exalens#1371). A flush is how the debug hardware
# sends a halted core to its state program, so the dump reads these through the debug hardware first.
CSRS_RESET_BY_FLUSH = ["cfg0", "mcycle", "mcycleh", "minstret", "minstreth", "intp_restore_pc"]

# The CSRs that every core stores. No 0x3xx CSR: reading one inside an interrupt handler makes the core return from
# the interrupt.
CSRS = {
    "cfg0": 0x7C0,
    "fcsr": 0x003,
    "vstart": 0x008,
    "vxsat": 0x009,
    "vxrm": 0x00A,
    "pmacfg0": 0x7C1,
    "pmacfg1": 0x7C2,
    "cfg1": 0x7C3,
    "hwa_mask": 0x7C4,
    "hwa_cfg": 0x7C5,
    "vgsrc": 0x7C6,
    "mcycle": 0xB00,
    "mcycleh": 0xB80,
    "minstret": 0xB02,
    "minstreth": 0xB82,
    "tt_cfg_qstatus": 0xBC0,
    "tt_cfg_bstatus": 0xBC1,
    "tt_cfg_sstatus0": 0xBC2,
    "tt_cfg_sstatus1": 0xBC3,
    "tt_cfg_sstatus2": 0xBC4,
    "tt_cfg_sstatus3": 0xBC5,
    "tt_cfg_sstatus4": 0xBC6,
    "tt_cfg_sstatus5": 0xBC7,
    "tt_cfg_sstatus6": 0xBC8,
    "tt_cfg_sstatus7": 0xBC9,
    "intp_restore_pc": 0xBCA,
    "vl": 0xC20,
    "vtype": 0xC21,
    "vlenb": 0xC22,
    "mhartid": 0xF14,
    "mhpmcounter3": 0xB03,
    "mhpmcounter3h": 0xB83,
    "mhpmcounter4": 0xB04,
    "mhpmcounter4h": 0xB84,
}


class BlackholeDumper(DeviceDumper):
    """The order in which a local Blackhole chip is read, and how its Tensix cores are stopped: by their debug
    hardware, except ncrisc, which has none and is sent to its state program by a software interrupt."""

    def __init__(self, device: Device):
        super().__init__(
            device,
            BlackholeNiuRequests(device),
            csrs=CSRS,
            interrupted_pc_csr="intp_restore_pc",
            csrs_reset_by_flush=CSRS_RESET_BY_FLUSH,
            helper_core_name="brisc",
            layout=TENSIX_L1_LAYOUT,
        )
        self.ncrisc_interrupt = ProgramEntryInterrupt(
            device, self.tensix_core_capture.core("ncrisc"), NCRISC_INTERRUPT_NUMBER
        )

    def check_can_dump(self) -> None:
        """Raises if a Tensix tile has its clock off: a read of such a tile is never answered, which stalls the
        host."""
        for location in self.tensix_locations:
            registers = self.device.get_block(location).get_register_store(NocId.NOC0)
            if registers.read_register("NIU_CFG_0_TILE_CLK_OFF", safe_mode=False):
                raise TTException(
                    f"Tensix tile {location.to_user_str()} has its clock off, so it cannot be read. "
                    "The dump needs the device powered: keep the workload's process alive while you dump."
                )

    def run_steps(self) -> None:
        self.attempt(
            "keep what the dump changes",
            lambda: self.keep_what_the_dump_changes(self.ncrisc_interrupt.changed_addresses()),
        )
        self.attempt("stop Tensix cores", self._stop_tensix_cores)
        self.attempt("Tensix L1", self.capture_tensix_l1)
        # The samples overwrite L1, so L1 is captured first. They show the cores as stopped, so the cores go to
        # their state program afterwards.
        self.attempt("Tensix debug bus", self.capture_tensix_debug_bus)
        self.attempt("Tensix cores", self.capture_tensix_cores)
        self.attempt("helper cores out of reset", lambda: self.helpers.release_from_reset(self.tiles_with_captured_l1))
        # The dump has stopped the cores, so it may read the interrupt registers that clear when read.
        self.attempt("Tensix registers", lambda: self.capture_tensix_registers(also_read=["pic_regs"]))
        self.attempt(
            "Tensix config registers",
            lambda: self.capture_core_regions("brisc", ["config_regs", "t0_gprs", "t1_gprs", "t2_gprs"]),
        )
        # trisc0 reads Dst with 32-bit loads: the mapping it has while RISC_DEST_ACCESS_CTRL_SEC0_fmt is 0 or 1.
        self.attempt("Tensix Dst", lambda: self.capture_core_regions("trisc0", ["dest"]))
        self.attempt("eth tiles", lambda: self.capture_tiles_by_readers("eth", leave_out=[]))
        self.attempt("eth cores", lambda: self.capture_cores("eth"))
        # A DRAM bank is 4 GiB, more than a reader's scratch holds.
        self.attempt("dram tiles", lambda: self.capture_tiles_by_readers("dram", leave_out=["dram_bank"]))
        self.attempt("dram cores", lambda: self.capture_cores("dram"))
        self.attempt("ARC", lambda: self.capture_block_by_host(self.device.arc_block))
        self.attempt("helper cores back in reset", self.helpers.return_to_reset)

    def _stop_tensix_cores(self) -> None:
        capture = self.tensix_core_capture
        capture.load_programs()
        self.ncrisc_interrupt.send_cores_to(self.tensix_locations, capture.programs["ncrisc"].code_address)
        capture.halt()
        # The last tile is a cheap sign that the ncriscs had time; every tile is asked afterwards.
        wait_until(lambda: self.ncrisc_interrupt.was_taken(self.tensix_locations[-1]), INTERRUPT_TIMEOUT)
        for tile_core in capture.cores_by_name["ncrisc"]:
            if not self.ncrisc_interrupt.was_taken(tile_core.risc_debug.location):
                in_reset = tile_core.risc_debug.is_in_reset()
                tile_core.status = CaptureStatus.CORE_IN_RESET if in_reset else CaptureStatus.INTERRUPT_NOT_TAKEN
        self.ncrisc_interrupt.disable(self.tensix_locations)
