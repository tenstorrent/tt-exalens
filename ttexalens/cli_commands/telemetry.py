# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""
Usage:
  telemetry [--tag=<tags>] [--list] [--diff] [--summary] [--all] [--watch=<seconds>] [-s] [-d <device-id>]

Options:
  --tag=<tags>        Comma separated list of telemetry tag names or IDs to read. [default: all]
  --list              Print a table with a row per tag and a column per device.
  --diff              Print only tags whose values differ between devices, apart from IDs and counters
                      that always differ. Implies --list.
  --summary           Print a table with a row per device and a column per main reading, to watch many
                      devices at once, such as all chips of a Galaxy.
  --all               Also print tags that the firmware does not publish or does not implement.
  --watch=<seconds>   Read and redraw the telemetry every given number of seconds, until Ctrl+C.
  -s, --simple        Print simple output, without table borders.

Description:
  Reads ARC firmware telemetry. For each device, prints a summary line (card, ASIC location, firmware,
  AICLK, temperature, power), then the tags in tables grouped by topic (board, power, thermal, clocks,
  AICLK arbitration, GDDR, Ethernet, harvesting, firmware), side by side as the terminal width allows.
  With --list, prints all tags in one table instead, with a column per device, so devices can be compared.
  When the columns of --list or --summary do not fit the width of the terminal, they continue in further
  tables below, so that no value is cut off: with many devices, --list prints a few devices per table.
  With --summary, prints one row per device instead: ASIC location, AICLK, ASIC and hottest GDDR temperature,
  Vcore, TDP, TDC and fan speed, or the tags named with --tag, and an alerts column that names every read
  tag in error or warning.
  Each value is shown in the units of its tag, or decoded into its fields: temperatures in °C, clocks
  in MHz, versions as major.minor.patch, enabled blocks as index ranges with their count. Identifiers and fields the
  firmware does not document are shown in hexadecimal. GDDR temperatures are top/bottom die of each of
  the two modules. GDDR corrected errors are read and write counts of each module, and uncorrected errors
  list the modules that had one. Ethernet status lists cores with a live heartbeat and links that are up.
  On Wormhole, Ethernet and GDDR status, the GDDR firmware version and the GDDR error tags are shown in
  hexadecimal, because their bit layout is documented for Blackhole only.
  Values are colored by meaning: red for errors, failures and thermal trips, yellow for warnings such
  as correctable errors, a temperature within 10 °C of the throttle limit, or power or current at 90% of
  its limit. Values that are not available are dimmed. Tags that the firmware does not publish or
  implement are hidden, unless they are named with --tag or --all is given.
  The tags are the ones that UMD defines, under UMD's names.

Examples:
  telemetry --tag vcore,tdp,tdc,asic_temperature           # Read power and temperature of the current device
  telemetry --tag aiclk,axiclk,arcclk                      # Read the clock frequencies
  telemetry --tag 14,timer_heartbeat -d all                # Read tags by ID or name on all devices
  telemetry --tag aiclk,tdp -s                             # Print without table borders
  telemetry --tag aiclk,tdp,asic_temperature --list -d all  # List tags with a column per device
"""

import time
from typing import Callable, TypeVar

from rich import box
from rich.cells import cell_len
from rich.columns import Columns
from rich.console import Group, RenderableType
from rich.live import Live
from rich.table import Table
from rich.text import Text
import tt_umd

from ttexalens import util
from ttexalens.command_parser import CommandMetadata, CommonCommandOptions, tt_docopt
from ttexalens.context import Context
from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device import Device
from ttexalens.exceptions import TTException
from ttexalens.firmware_telemetry import fixed_16_16, telemetry_tags_by_id, telemetry_tags_map
from ttexalens.rich_formatters import console
from ttexalens.uistate import UIState


def is_supported(device: Device, location: OnChipCoordinate, neo_id: int | None = None) -> bool:
    return (device.is_wormhole() or device.is_blackhole()) and device.firmware_telemetry.is_supported


command_metadata = CommandMetadata(
    short_name="tel",
    long_name="telemetry",
    type="high-level",
    description=__doc__,
    common_option_names=[CommonCommandOptions.Device],
    is_supported=is_supported,
)


Tag = tt_umd.TelemetryTag


def umd_ids(*tags: tt_umd.TelemetryTag) -> list[int]:
    return [tag.value for tag in tags]


# Tags shown together, by topic. Tags missing here, such as ones that a newer UMD adds, go to "Other".
TAG_GROUPS: dict[str, list[int]] = {
    "Board": umd_ids(
        Tag.BOARD_ID_HIGH,
        Tag.BOARD_ID_LOW,
        Tag.ASIC_ID,
        Tag.ASIC_ID_HIGH,
        Tag.ASIC_ID_LOW,
        Tag.ASIC_LOCATION,
        Tag.PCIE_USAGE,
        Tag.NOC_TRANSLATION,
    ),
    "Power": umd_ids(
        Tag.VCORE, Tag.VDD_LIMITS, Tag.TDP, Tag.TDP_LIMIT_MAX, Tag.TDC, Tag.TDC_LIMIT_MAX, Tag.BOARD_POWER_LIMIT
    ),
    "Thermal": umd_ids(
        Tag.ASIC_TEMPERATURE,
        Tag.THM_LIMIT_THROTTLE,
        Tag.THM_LIMIT_SHUTDOWN,
        Tag.VREG_TEMPERATURE,
        Tag.BOARD_TEMPERATURE,
        Tag.THERM_TRIP_COUNT,
        Tag.FAN_SPEED,
        Tag.FAN_RPM,
    ),
    "Clocks": umd_ids(
        Tag.AICLK,
        Tag.AICLK_LIMIT_MAX,
        Tag.AXICLK,
        Tag.ARCCLK,
        Tag.L2CPUCLK0,
        Tag.L2CPUCLK1,
        Tag.L2CPUCLK2,
        Tag.L2CPUCLK3,
    ),
    "AICLK arbitration": umd_ids(Tag.AICLK_ARB_MIN, Tag.AICLK_ARB_MAX, Tag.ENABLED_MIN_ARB, Tag.ENABLED_MAX_ARB),
    "GDDR": umd_ids(
        Tag.ENABLED_GDDR,
        Tag.DDR_STATUS,
        Tag.DDR_SPEED,
        Tag.MAX_GDDR_TEMP,
        Tag.GDDR_0_1_TEMP,
        Tag.GDDR_2_3_TEMP,
        Tag.GDDR_4_5_TEMP,
        Tag.GDDR_6_7_TEMP,
        Tag.GDDR_0_1_CORR_ERRS,
        Tag.GDDR_2_3_CORR_ERRS,
        Tag.GDDR_4_5_CORR_ERRS,
        Tag.GDDR_6_7_CORR_ERRS,
        Tag.GDDR_UNCORR_ERRS,
        Tag.GDDR_FW_VERSION,
    ),
    "Ethernet": umd_ids(Tag.ENABLED_ETH, Tag.ETH_LIVE_STATUS, Tag.ETH_FW_VERSION),
    "Harvesting": umd_ids(Tag.HARVESTING_STATE, Tag.ENABLED_TENSIX_COL, Tag.ENABLED_L2CPU),
    "Firmware": umd_ids(
        Tag.FLASH_BUNDLE_VERSION,
        Tag.CM_FW_VERSION,
        Tag.DM_APP_FW_VERSION,
        Tag.DM_BL_FW_VERSION,
        Tag.L2CPU_FW_VERSION,
        Tag.TT_FLASH_VERSION,
        Tag.UPDATE_TELEM_SPEED,
        Tag.TELEMETRY_ENUM_COUNT,
        Tag.TIMER_HEARTBEAT,
    ),
}

# Tags read for every device, even when not requested: the summary line and the limits that values are judged by
CONTEXT_TAGS = umd_ids(Tag.ASIC_LOCATION, Tag.AICLK, Tag.ASIC_TEMPERATURE, Tag.TDP)
CONTEXT_TAGS += umd_ids(Tag.THM_LIMIT_THROTTLE, Tag.ENABLED_ETH, Tag.TDP_LIMIT_MAX, Tag.TDC_LIMIT_MAX)

# Columns of --summary when no tags are named: (header, tag ID)
SUMMARY_COLUMNS = [
    ("Loc", Tag.ASIC_LOCATION.value),
    ("AICLK", Tag.AICLK.value),
    ("ASIC", Tag.ASIC_TEMPERATURE.value),
    ("GDDR max", Tag.MAX_GDDR_TEMP.value),
    ("Vcore", Tag.VCORE.value),
    ("TDP", Tag.TDP.value),
    ("TDC", Tag.TDC.value),
    ("Fan", Tag.FAN_SPEED.value),
]

GDDR_CORRECTED_ERROR_TAGS = umd_ids(
    Tag.GDDR_0_1_CORR_ERRS, Tag.GDDR_2_3_CORR_ERRS, Tag.GDDR_4_5_CORR_ERRS, Tag.GDDR_6_7_CORR_ERRS
)

# Styles that value_style gives to errors and warnings, and the tags it can give them to.
# --summary reads only these for its alerts column, so that it stays quick with many devices.
ALERT_STYLES = ("bold red", "yellow")
ALERT_TAGS = umd_ids(Tag.TDP, Tag.TDC, Tag.ASIC_TEMPERATURE, Tag.ETH_LIVE_STATUS, Tag.DDR_STATUS)
ALERT_TAGS += [*GDDR_CORRECTED_ERROR_TAGS, *umd_ids(Tag.GDDR_UNCORR_ERRS, Tag.THERM_TRIP_COUNT)]

# Values that mean "nothing to show"
INACTIVE_TEXTS = {"N/A", "not implemented", "not reported", "none", "no fan control"}

# Tags that differ between devices by nature, left out of --diff: board and ASIC IDs, ASIC location, heartbeat
DIFF_IGNORED_TAGS = set(
    umd_ids(Tag.BOARD_ID_LOW, Tag.ASIC_ID, Tag.ASIC_ID_HIGH, Tag.ASIC_ID_LOW, Tag.ASIC_LOCATION, Tag.TIMER_HEARTBEAT)
)

GDDR_TEMPERATURE_TAGS = set(umd_ids(Tag.GDDR_0_1_TEMP, Tag.GDDR_2_3_TEMP, Tag.GDDR_4_5_TEMP, Tag.GDDR_6_7_TEMP))
GDDR_TEMPERATURE_NOTE = "GDDR temperatures: top/bottom die of each module"

# Approximate width of one grouped table, used to fit as many side by side as the terminal allows
GROUP_TABLE_WIDTH = 58

# Width that a device column of --list keeps when the devices do not fit side by side. Longer values wrap.
LIST_COLUMN_WIDTH = 20

TagValues = dict[int, int | None]  # tag ID -> raw value, or None if the firmware does not publish the tag
T = TypeVar("T")


def group_tags(tags: list[tuple[str, int]]) -> dict[str, list[tuple[str, int]]]:
    """Splits the requested tags into TAG_GROUPS, keeping group order and skipping empty groups."""
    requested = dict((tag_id, name) for name, tag_id in tags)
    groups: dict[str, list[tuple[str, int]]] = {}
    grouped: set[int] = set()
    for group, tag_ids in TAG_GROUPS.items():
        rows = [(requested[tag_id], tag_id) for tag_id in tag_ids if tag_id in requested]
        if rows:
            groups[group] = rows
            grouped.update(tag_ids)
    other = [(name, tag_id) for name, tag_id in tags if tag_id not in grouped]
    if other:
        groups["Other"] = other
    return groups


def parse_tags(tags_arg: str | None) -> list[tuple[str, int]]:
    """Turns the --tag argument into a list of (name, id) pairs, ordered by tag ID when all tags are requested.
    Raises TTException for an unknown tag name or ID.
    """
    if not tags_arg or tags_arg == "all":
        return [(tag.name, tag_id) for tag_id, tag in telemetry_tags_by_id.items()]

    tags: list[tuple[str, int]] = []
    for tag in tags_arg.split(","):
        tag = tag.strip()
        try:
            tag_id = int(tag, 0)
        except ValueError:
            tag_id = telemetry_tags_map.get(tag.lower(), -1)
            if tag_id < 0:
                raise TTException(f"Unknown telemetry tag '{tag}'. Run 'telemetry --all' to list all tags.")
        if tag_id not in telemetry_tags_by_id:
            raise TTException(f"Unknown telemetry tag ID {tag_id}. Run 'telemetry --all' to list all tags.")
        tags.append((telemetry_tags_by_id[tag_id].name, tag_id))
    return tags


def read_values(device: Device, tag_ids: list[int]) -> TagValues:
    """Reads the given tags of a device. Tags the firmware does not publish read as None."""
    telemetry = device.firmware_telemetry
    return {
        tag_id: device.read_firmware_telemetry_entry(None, tag_id) if telemetry.is_entry_available(tag_id) else None
        for tag_id in dict.fromkeys(tag_ids)
    }


def is_shown(tag_id: int, values: TagValues) -> bool:
    """Whether a tag has something to show: the firmware publishes it and implements it."""
    return values.get(tag_id) is not None and telemetry_tags_by_id[tag_id].implemented


def format_value(device: Device, tag_id: int, raw: int | None) -> str:
    return "N/A" if raw is None else device.firmware_telemetry.format_entry(tag_id, raw)


def value_style(device: Device, tag_id: int, raw: int | None, text: str, values: TagValues) -> str | None:
    """Returns the style that tells what a value means: red for errors, yellow for warnings, dim for nothing to show.

    Args:
        device (Device): The device the value was read from. Its architecture decides how status tags are judged.
        tag_id (int): ID of the tag.
        raw (int | None): Raw value of the tag, or None if the firmware does not publish it.
        text (str): The formatted value.
        values (TagValues): All values read from the same device, for limits that the value is judged by.

    Returns:
        str | None: A Rich style, or None for a normal value.
    """
    if raw is None or text in INACTIVE_TEXTS or text == "disabled":
        return "dim"
    if tag_id in (Tag.GDDR_UNCORR_ERRS.value, Tag.THERM_TRIP_COUNT.value):
        return "bold red" if raw else None
    if tag_id in GDDR_CORRECTED_ERROR_TAGS:
        return "yellow" if raw else None
    if device.firmware_telemetry.status_has_error(tag_id, raw, values):
        return "bold red"
    if tag_id == Tag.ASIC_TEMPERATURE.value:
        throttle = values.get(Tag.THM_LIMIT_THROTTLE.value)
        celsius = fixed_16_16(raw)
        if throttle and celsius >= throttle:
            return "bold red"
        return "yellow" if throttle and celsius >= throttle - 10 else None
    if tag_id in (Tag.TDP.value, Tag.TDC.value):
        limit = values.get(Tag.TDP_LIMIT_MAX.value if tag_id == Tag.TDP.value else Tag.TDC_LIMIT_MAX.value)
        return "yellow" if limit and raw >= 0.9 * limit else None
    return None


def value_cell(device: Device, tag_id: int, values: TagValues) -> Text:
    raw = values.get(tag_id)
    text = format_value(device, tag_id, raw)
    return Text(text, style=value_style(device, tag_id, raw, text, values) or "")


def value_cells(devices: list[Device], tag_ids: list[int], values: dict[int, TagValues]) -> dict[tuple[int, int], Text]:
    """Returns the cell of each given tag of each device, by device ID and tag ID."""
    return {(d.id, tag_id): value_cell(d, tag_id, values[d.id]) for d in devices for tag_id in tag_ids}


def titled_table(title: str, simple_print: bool, show_header: bool = True, caption: str | None = None) -> Table:
    """An empty table in the style of the command: with borders, or without them for simple output."""
    return Table(
        title=title,
        title_style="bold magenta",
        caption=caption,
        caption_style="dim",
        box=box.SIMPLE if simple_print else box.ROUNDED,
        show_header=show_header,
    )


def device_summary(device: Device, values: TagValues) -> Text:
    """One line that identifies a device and shows its main readings."""
    summary = Text(f"Device {device.id}", style="bold green")
    parts: list[str] = []
    parts.append(str(device.board_type))
    asic_location = values.get(Tag.ASIC_LOCATION.value)
    if asic_location is not None:
        parts.append(f"ASIC {asic_location}")
    parts.append(f"firmware {device.firmware_version}")
    for tag_id, label in ((Tag.AICLK.value, "AICLK "), (Tag.ASIC_TEMPERATURE.value, ""), (Tag.TDP.value, "")):
        if values.get(tag_id) is not None:
            parts.append(label + format_value(device, tag_id, values[tag_id]))
    summary.append(" · " + " · ".join(parts))
    return summary


def group_table(
    title: str, rows: list[tuple[str, Text]], simple_print: bool, width: int, caption: str | None = None
) -> Table:
    """A titled two-column table of one group. Values wrap so the table stays within the given width."""
    table = titled_table(title, simple_print, show_header=False, caption=caption)
    tag_width = max(len(name) for name, _ in rows)
    table.add_column(style="cyan", no_wrap=True)
    # Borders and padding take 7 characters
    table.add_column(style="green", max_width=max(12, width - tag_width - 7))
    for name, value in rows:
        table.add_row(name, value)
    return table


def gddr_temperature_note(rows: list[tuple[str, int]]) -> str | None:
    """A note that explains the GDDR temperature pairs, when the rows show them."""
    return GDDR_TEMPERATURE_NOTE if any(tag_id in GDDR_TEMPERATURE_TAGS for _, tag_id in rows) else None


def needed_width(table: Table) -> int:
    """Returns the width below which the table has to cut values off, given the minimum widths of its columns."""
    # Measured on a console wide enough that the answer is not limited to the width of the real one
    return console.measure(table, options=console.options.update_width(10 * console.width)).minimum


def one_line_width(header: str, cells: list[Text]) -> int:
    """Returns the width that a column needs to show its header and each of its cells on one line."""
    return max([cell_len(header), *(cell.cell_len for cell in cells)])


def fit_tables(build: Callable[[list[T]], Table], columns: list[T]) -> list[Table]:
    """Splits columns over as many tables as it takes for every table to fit the width of the console.

    Args:
        build (Callable[[list[T]], Table]): Makes the table that shows the given columns. It sets the minimum width
            of each column that must not shrink, because Rich measures a column by its longest word.
        columns (list[T]): What the table has a column for, such as devices or tags.

    Returns:
        list[Table]: Tables that together show all columns, each with as many columns as fit.
    """
    tables: list[Table] = []
    shown: list[T] = []
    for column in columns:
        if shown and needed_width(build(shown + [column])) > console.width:
            tables.append(build(shown))
            shown = []
        shown.append(column)
    tables.append(build(shown))
    return tables


def render_grouped(
    devices: list[Device], tags: list[tuple[str, int]], values: dict[int, TagValues], show_all: bool, simple_print: bool
) -> RenderableType:
    columns = max(1, console.width // GROUP_TABLE_WIDTH)
    table_width = console.width // columns - 1
    renderables: list[RenderableType] = []
    for device in devices:
        device_values = values[device.id]
        shown = [(name, tag_id) for name, tag_id in tags if show_all or is_shown(tag_id, device_values)]
        tables = [
            group_table(
                group,
                [(name, value_cell(device, tag_id, device_values)) for name, tag_id in rows],
                simple_print,
                table_width,
                caption=gddr_temperature_note(rows),
            )
            for group, rows in group_tags(shown).items()
        ]
        renderables += [device_summary(device, device_values), Columns(tables, padding=(0, 1)), Text("")]
    return Group(*renderables)


def render_list(
    devices: list[Device],
    tags: list[tuple[str, int]],
    values: dict[int, TagValues],
    show_all: bool,
    diff_only: bool,
    simple_print: bool,
) -> RenderableType:
    rows = [(name, tag_id) for name, tag_id in tags if show_all or any(is_shown(tag_id, values[d.id]) for d in devices)]
    cells = value_cells(devices, [tag_id for _, tag_id in rows], values)
    if diff_only:
        # Compare the style as well as the text: values that round to the same text can still fall on
        # different sides of a limit, such as a temperature at the throttle limit.
        def differs(tag_id: int) -> bool:
            return len({(cells[d.id, tag_id].plain, str(cells[d.id, tag_id].style)) for d in devices}) > 1

        rows = [(name, tag_id) for name, tag_id in rows if tag_id not in DIFF_IGNORED_TAGS and differs(tag_id)]
    groups = group_tags(rows)

    def build(shown: list[Device]) -> Table:
        title = "Firmware telemetry"
        if len(shown) < len(devices):
            title += f" · devices {shown[0].id} to {shown[-1].id}"
        # The header stays in simple mode, because it names the devices
        table = titled_table(title, simple_print)
        table.add_column("ID", style="cyan", no_wrap=True, justify="right")
        table.add_column("Tag", style="cyan", no_wrap=True)
        for device in shown:
            # A column is never squeezed below this width: devices that do not fit go to the next table
            header = f"Device {device.id}"
            widest = one_line_width(header, [cells[device.id, tag_id] for _, tag_id in rows])
            table.add_column(header, style="green", min_width=min(widest, LIST_COLUMN_WIDTH))
        for index, (group, group_rows) in enumerate(groups.items()):
            table.add_row("", Text(group, style="bold magenta"), *["" for _ in shown])
            for name, tag_id in group_rows:
                table.add_row(str(tag_id), name, *[cells[device.id, tag_id] for device in shown])
            if index < len(groups) - 1:
                table.add_section()
        if not rows:
            table.add_row("", Text("no differences" if diff_only else "no tags", style="dim"), *["" for _ in shown])
        return table

    renderables: list[RenderableType] = [device_summary(device, values[device.id]) for device in devices]
    renderables += fit_tables(build, devices)
    note = gddr_temperature_note(rows)
    if note:
        renderables.append(Text(note, style="dim"))
    return Group(*renderables)


def alerts(device: Device, values: TagValues) -> Text:
    """Names the tags of a device whose values are errors, then those that are warnings, in their colors."""
    names: dict[str, list[str]] = {style: [] for style in ALERT_STYLES}
    for tag_id, raw in values.items():
        style = value_style(device, tag_id, raw, format_value(device, tag_id, raw), values)
        if style in names:
            names[style].append(telemetry_tags_by_id[tag_id].name)
    alert = Text(", ").join(Text(name, style=style) for style in ALERT_STYLES for name in names[style])
    return alert if alert.plain else Text("-", style="dim")


def render_summary(
    devices: list[Device], columns: list[tuple[str, int]], values: dict[int, TagValues], simple_print: bool
) -> RenderableType:
    """Tables with a row per device, so that many devices fit on one screen. The last column names the alerts."""
    device_alerts = {device.id: alerts(device, values[device.id]) for device in devices}
    cells = value_cells(devices, [tag_id for _, tag_id in columns], values)

    # A tag ID of None stands for the alerts column
    def build(shown: list[tuple[str, int | None]]) -> Table:
        table = titled_table("Firmware telemetry", simple_print)
        table.add_column("Device", style="bold green", no_wrap=True, justify="right")
        table.add_column("Card", style="cyan", no_wrap=True)
        for header, tag_id in shown:
            if tag_id is None:
                # Only the alerts wrap
                table.add_column(header)
            else:
                width = one_line_width(header, [cells[device.id, tag_id] for device in devices])
                table.add_column(header, style="green", no_wrap=True, justify="right", min_width=width)
        for device in devices:
            table.add_row(
                str(device.id),
                str(device.board_type),
                *[device_alerts[device.id] if tag_id is None else cells[device.id, tag_id] for _, tag_id in shown],
            )
        return table

    return Group(*fit_tables(build, [*columns, ("Alerts", None)]))


def run(cmd_text: str, context: Context, ui_state: UIState):
    dopt = tt_docopt(command_metadata, cmd_text)
    try:
        tags = parse_tags(dopt.args["--tag"])
    except TTException as e:
        util.ERROR(str(e))
        return None
    # Tags named with --tag are always shown
    tags_named = bool(dopt.args["--tag"] and dopt.args["--tag"] != "all")
    show_all = dopt.args["--all"] or tags_named
    diff_only = dopt.args["--diff"]
    list_view = dopt.args["--list"] or diff_only
    summary_view = dopt.args["--summary"]
    if summary_view and list_view:
        util.ERROR("--summary prints a row per device and cannot be combined with --list or --diff.")
        return None
    # Tags named with --tag become the columns of --summary
    summary_columns = tags if tags_named else SUMMARY_COLUMNS
    simple_print = dopt.args["--simple"]

    interval: float | None = None
    if dopt.args["--watch"] is not None:
        try:
            interval = float(dopt.args["--watch"])
        except ValueError:
            interval = 0
        if interval <= 0:
            util.ERROR(f"Invalid --watch interval '{dopt.args['--watch']}'. Give a number of seconds above 0.")
            return None

    devices = list(dopt.for_each(CommonCommandOptions.Device, context, ui_state))
    for device in devices:
        if not is_supported(device, ui_state.current_location):
            util.ERROR(
                f"Firmware telemetry is not supported on device {device.id}. "
                f"It needs a Wormhole or Blackhole device with firmware 18.4 or newer."
            )
            return None
    if diff_only and len(devices) < 2:
        util.ERROR("--diff compares devices. Select more than one, for example with -d all.")
        return None

    if summary_view:
        tag_ids = [tag_id for _, tag_id in summary_columns] + CONTEXT_TAGS + ALERT_TAGS
    else:
        tag_ids = [tag_id for _, tag_id in tags] + CONTEXT_TAGS

    def collect() -> dict[int, TagValues]:
        return {device.id: read_values(device, tag_ids) for device in devices}

    def render(values: dict[int, TagValues]) -> RenderableType:
        if summary_view:
            return render_summary(devices, summary_columns, values, simple_print)
        if list_view:
            return render_list(devices, tags, values, show_all, diff_only, simple_print)
        return render_grouped(devices, tags, values, show_all, simple_print)

    if interval is None:
        console.print(render(collect()))
        return None

    def render_watched() -> RenderableType:
        # Read every device first, so the screen is redrawn once, with values and time of the same reading
        values = collect()
        footer = Text(f"Updated {time.strftime('%H:%M:%S')}, every {interval:g} s. Press Ctrl+C to stop.", style="dim")
        return Group(render(values), footer)

    # The full screen mode overwrites each line in place. The normal mode erases the old lines before it
    # writes the new ones, which makes the bottom of the output blink on every refresh.
    frame = render_watched()
    try:
        with Live(frame, console=console, auto_refresh=False, screen=True) as live:
            while True:
                time.sleep(interval)
                frame = render_watched()
                live.update(frame, refresh=True)
    except KeyboardInterrupt:
        pass
    # Leaving the full screen clears it, so print the last reading to keep it
    console.print(frame)
    return None
