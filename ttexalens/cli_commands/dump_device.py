# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC
#
# SPDX-License-Identifier: Apache-2.0
"""
Usage:
  dump-device <file> [-d <device>...]

Arguments:
  file  Path of the SQLite file to write; it must not exist yet. With more than one device, the device ID is added before the extension.

Description:
  Captures the L1, registers and core state of every tile of a device, and the debug bus of its Tensix tiles,
  into an SQLite file. It stops every core of the Tensix, Ethernet and DRAM tiles and overwrites part of L1, so
  reset the device afterwards. The dump is best effort: what cannot be read is listed with the reason, and the
  rest is saved.
"""

import os
import sqlite3

from ttexalens import util
from ttexalens.command_parser import CommandMetadata, CommonCommandOptions, tt_docopt
from ttexalens.context import Context
from ttexalens.device import Device
from ttexalens.device_dump import CaptureStatus
from ttexalens.uistate import UIState

command_metadata = CommandMetadata(
    short_name="dump",
    long_name="dump-device",
    type="high-level",
    description=__doc__,
    common_option_names=[CommonCommandOptions.Device],
)


def run(cmd_text: str, context: Context, ui_state: UIState) -> list[dict[str, str]]:
    dopt = tt_docopt(command_metadata, cmd_text)
    devices: list[Device] = list(dopt.for_each(CommonCommandOptions.Device, context, ui_state))
    root, extension = os.path.splitext(dopt.args["<file>"])
    paths = [dopt.args["<file>"] if len(devices) == 1 else f"{root}.device{device.id}{extension}" for device in devices]
    # The dump changes the device, so the paths are checked before it starts: there is no second try.
    for path in paths:
        if os.path.exists(path) or not os.access(os.path.dirname(os.path.abspath(path)), os.W_OK):
            util.ERROR(f"Cannot write {path}: it exists already or its directory cannot be written.")
            return []
    for device, path in zip(devices, paths):
        device.dump(path)
        database = sqlite3.connect(path)
        captured, regions = database.execute(
            "SELECT SUM(Status = ?), COUNT(*) FROM dump_device_memory", (CaptureStatus.CAPTURED.value,)
        ).fetchone()
        (duration_seconds,) = database.execute("SELECT DurationSeconds FROM dump_devices").fetchone()
        util.INFO(
            f"Device {device.id}: {captured} of {regions} regions captured in {duration_seconds:.2f} s, saved to {path}"
        )
        for step, error in database.execute("SELECT Step, Error FROM dump_errors"):
            util.ERROR(f"Device {device.id}: step '{step}' failed: {error}")
        database.close()
    return []
