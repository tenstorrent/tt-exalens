# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0
"""A dump of everything that can be read from a device after a workload hung: L1, registers, core state and the
debug bus of the Tensix tiles.

The host reads little of it itself. The cores of the Tensix tiles store and collect it in their tile's L1, with
small programs that the dump loads, and each tile's NIU sends L1 to a host buffer. The dump reaches the chip
through `Device`, like the rest of tt-exalens.

Start at `Device.dump()`, which only a local Blackhole chip implements, and read the files in this order:

- `dump.py`: the result, `DumpFile`, an SQLite file that is written while the device is read.
- `dumper.py`: `DeviceDumper.run()`, which creates the file and runs the chip's steps, and one method per step: one
  kind of content read in one way.
- `blackhole/dumper.py`: `BlackholeDumper`, the order of the steps on a Blackhole chip, the L1 they use and how
  its Tensix cores are stopped.
- `debug_bus_samples.py`: `DebugBusSamples`, with which each Tensix tile's debug hardware writes samples of the
  tile's debug bus into L1.
- `core_state_capture.py`: `CoreStateCapture`, the cores of the tiles of one type, each of which stores its own
  state, and `TileCore`, what the dump has of one core.
- `riscv_programs.py`: the code the dump puts on cores, built with `RiscvProgramWriter`: `StoreStateProgram`, with
  which a core stores its own state in L1, and code that one core per Tensix tile runs for the dump, such as
  `copy_registers_code`.
- `helper_cores.py`: `HelperCores`, which makes one core per Tensix tile run such code on the tiles where it can,
  and takes it out of reset where it is in reset.
- `multi_tile_core_debug.py`: `MultiTileCoreDebug`, which halts cores and sends them to a program on many tiles at
  once, through their debug hardware.
- `blackhole/program_entry_interrupt.py`: `ProgramEntryInterrupt`, which sends the Tensix cores that have no debug
  hardware to their state program.
- `niu_requests.py`: `NiuRequests`, with which the host makes a tile's NIU send memory to it and a core makes it read
  another tile, and `blackhole/niu_requests.py`: `BlackholeNiuRequests`, which does it with a Blackhole's request
  registers.
- `utils.py`: what several of these files share: `AddressRange`, the NoC address of a region and of a register,
  `wait_until` and `round_up`.

Code that only one chip can use is in that chip's folder.

tt-exalens tells the dump which tiles, regions, registers and cores exist.
"""

from ttexalens.device_dump.dump import CaptureStatus

__all__ = ["CaptureStatus"]
