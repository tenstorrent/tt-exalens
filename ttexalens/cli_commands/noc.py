# SPDX-FileCopyrightText: © 2025 Tenstorrent AI ULC
# SPDX-License-Identifier: Apache-2.0

"""
Usage:
    noc [-d <device>] [--noc <noc-id>] [-l <loc>] [-s]
    noc status [-d <device>] [--noc <noc-id>] [-l <loc>] [-s]
    noc all [-d <device>] [-l <loc>] [-s]
    noc register (<reg-names> | --search <reg-pattern> [--max <max-regs>]) [-d <device>] [--noc <noc-id>] [-l <loc>] [-s]


Arguments:
    reg-names         Name of specific NOC register(s) to display, can be comma-separated


Options:
    --noc <noc-id>          Identifier for the NOC, a number or name (case-insensitive): 0/NOC0, 1/NOC1, 2/SYSTEM_NOC (default: each NOC of the device)
    --search <reg-pattern>  Pattern in wildcard format for finding registers (mutually exclusive with <reg-names>)
    --max <max-regs>        Limit --search output (default: 10, use --max "all" to print all matches)
    -s, --simple            Print simple output


Description:
    Displays NOC (Network on Chip) registers.
        • "noc" is a shortcut for "noc status".
        • "noc status" prints status registers for transaction counters (for SYSTEM_NOC on a Quasar Tensix tile: the SMN node's frame and error counters).
        • "noc all" prints all registers.
        • "noc register <reg-names>" prints specific register(s) by name.
        • "noc register --search <reg-pattern>" searches through all registers with the given wildcard pattern.


Examples:
    noc status -d 0 -l 0,0                      # Prints status registers for device 0 on 0,0
    noc status -s                               # Prints status registers with simple output
    noc register NIU_MST_RD_REQ_SENT            # Prints a specific register value
    noc register NIU_MST_RD_REQ_SENT,NIU_MST_RD_DATA_WORD_RECEIVED  # Prints multiple registers
    noc register --search *_RD* --max all       # Show all registers that have "_RD" in their name
"""

from ttexalens import util
from ttexalens.util import search
from ttexalens.context import Context, NocId, to_noc_id
from ttexalens.coordinate import OnChipCoordinate
from ttexalens.device import Device
from ttexalens.register_store import (
    NocConfigurationRegisterDescription,
    NocControlRegisterDescription,
    NocStatusRegisterDescription,
    RegisterDescription,
    RegisterStore,
)
from ttexalens.uistate import UIState
from ttexalens.rich_formatters import formatter
from ttexalens.command_parser import CommandMetadata, tt_docopt, CommonCommandOptions

command_metadata = CommandMetadata(
    short_name="nc",
    long_name="noc",
    type="high-level",
    description=__doc__,
    common_option_names=[CommonCommandOptions.Device, CommonCommandOptions.Location],
)


def is_noc_register_description(description: RegisterDescription) -> bool:
    return isinstance(
        description,
        (NocStatusRegisterDescription, NocConfigurationRegisterDescription, NocControlRegisterDescription),
    )


def get_noc_register_names(register_store: RegisterStore) -> list[str]:
    """
    Get the names of all NOC registers from the register store.

    Args:
        register_store: The register store to query.

    Returns:
        A list of NOC register names.
    """
    return [
        name
        for name in register_store.get_register_names()
        if is_noc_register_description(register_store.get_register_description(name))
    ]


###############################################################################
# Register Definitions and Extraction
###############################################################################
def read_register_with_address(register_store: RegisterStore, reg_name: str) -> tuple[str, int, int]:
    """
    Read a register and return its name, address, and value.

    Args:
        register_store: The register store to read from
        reg_name: Name of the register to read

    Returns:
        Tuple containing (name, address, value)
    """
    desc = register_store.get_register_description(reg_name)
    address = desc.noc_address if desc.noc_address is not None else 0
    value = register_store.read_register(reg_name)
    return (reg_name, address, value)


def get_noc_status_registers(
    loc: OnChipCoordinate, device: Device, noc_id: NocId
) -> dict[str, list[tuple[str, int, int]]]:
    """
    Get all NOC status registers organized by groups: the transaction counters of an NIU, or the frame and
    error counters of an SMN node, whichever the NOC's register store has.

    Args:
        loc: On-chip coordinate
        device: Device object
        noc_id: NOC identifier

    Returns:
        Dictionary of register groups, each containing list of (name, address, value) tuples
    """
    niu_register_groups = {
        "Transaction Counters (Sent)": {
            "nonposted write reqs sent": "NIU_MST_NONPOSTED_WR_REQ_SENT",
            "posted write reqs sent": "NIU_MST_POSTED_WR_REQ_SENT",
            "nonposted write words sent": "NIU_MST_NONPOSTED_WR_DATA_WORD_SENT",
            "posted write words sent": "NIU_MST_POSTED_WR_DATA_WORD_SENT",
            "write acks received": "NIU_MST_WR_ACK_RECEIVED",
            "read reqs sent": "NIU_MST_RD_REQ_SENT",
            "read words received": "NIU_MST_RD_DATA_WORD_RECEIVED",
            "read resps received": "NIU_MST_RD_RESP_RECEIVED",
        },
        "Transaction Counters (Received)": {
            "nonposted write reqs received": "NIU_SLV_NONPOSTED_WR_REQ_RECEIVED",
            "posted write reqs received": "NIU_SLV_POSTED_WR_REQ_RECEIVED",
            "nonposted write words received": "NIU_SLV_NONPOSTED_WR_DATA_WORD_RECEIVED",
            "posted write words received": "NIU_SLV_POSTED_WR_DATA_WORD_RECEIVED",
            "write acks sent": "NIU_SLV_WR_ACK_SENT",
            "read reqs received": "NIU_SLV_RD_REQ_RECEIVED",
            "read words sent": "NIU_SLV_RD_DATA_WORD_SENT",
            "read resps sent": "NIU_SLV_RD_RESP_SENT",
        },
    }
    smn_register_groups = {
        "Frame Counters": {
            "frames sent": "SMN_FRAME_CNT_SENT",
            "frames received": "SMN_FRAME_CNT_RECEIVED",
        },
        "Error Counters": {
            "frames with errors": "SMN_FRAME_ERR_CNT",
            "ECC errors": "SMN_SLV_ECC_ERR_CNT",
        },
    }

    register_store = device.get_block(loc).get_register_store(noc_id)
    register_names = set(register_store.get_register_names())
    register_groups: dict[str, dict[str, str]] = next(
        (
            groups
            for groups in (niu_register_groups, smn_register_groups)
            if all(name in register_names for registers in groups.values() for name in registers.values())
        ),
        {},
    )
    noc_registers: dict[str, list[tuple[str, int, int]]] = {group_name: [] for group_name in register_groups.keys()}
    for group_name, registers in register_groups.items():
        for register_desc, reg_name in registers.items():
            _, address, value = read_register_with_address(register_store, reg_name)
            noc_registers[group_name].append((register_desc, address, value))
    return noc_registers


def get_all_noc_registers(loc: OnChipCoordinate, device: Device) -> dict[str, list[tuple[str, int, int]]]:
    """
    Get all NOC registers for each NOC of the device.

    Args:
        loc: On-chip coordinate
        device: Device object

    Returns:
        Dictionary of all register values for each NOC
    """
    registers = {}
    for noc_id in device.available_nocs:
        register_names = get_noc_register_names(device.get_block(loc).get_register_store(noc_id))
        registers[f"{noc_id.name} Registers"] = get_noc_registers(device, loc, noc_id, register_names)

    return registers


def get_noc_registers(
    device: Device, loc: OnChipCoordinate, noc_id: NocId, register_names: list[str]
) -> list[tuple[str, int, int]]:
    """
    Get NOC register values with their addresses.

    Args:
        device: Device object
        loc: On-chip coordinate
        noc_id: NOC identifier
        register_names: List of register names to read

    Returns:
        List of tuples containing (name, address, value)
    """
    register_store = device.get_block(loc).get_register_store(noc_id)
    result = []
    for name in register_names:
        result.append(read_register_with_address(register_store, name))
    return result


###############################################################################
# NOC Register Display Functions
###############################################################################
def display_noc_status_registers(
    loc: OnChipCoordinate, device: Device, noc_id: NocId, simple_print: bool = False
) -> None:
    """
    Display status registers for a specific NOC.

    Args:
        loc: On-chip coordinate
        device: Device object
        noc_id: NOC identifier
        simple_print: Whether to use simplified output format
    """
    formatter.print_header(f"{noc_id.name} Status Registers", "bold")
    noc_registers = get_noc_status_registers(loc, device, noc_id)
    if not noc_registers:
        util.ERROR(f"No status registers for {noc_id.name}")
        return
    grouping = [list(noc_registers.keys())]

    # Use the shared formatter API
    display_grouped_data(noc_registers, grouping, simple_print=simple_print)


def display_all_noc_registers(loc: OnChipCoordinate, device: Device, simple_print: bool = False) -> None:
    """
    Display all registers for each NOC of the device.

    Args:
        loc: On-chip coordinate
        device: Device object
        simple_print: Whether to use simplified output format
    """
    formatter.print_header("All NOC Registers", "bold")
    noc_registers = get_all_noc_registers(loc, device)

    # Get all register group names for grouping
    group_names = list(noc_registers.keys())
    grouping = [group_names]

    # Use the shared formatter API
    display_grouped_data(noc_registers, grouping, simple_print=simple_print)


def display_all_noc_status_registers(loc: OnChipCoordinate, device: Device, simple_print: bool = False) -> None:
    """
    Display status registers for each NOC of the device.

    Args:
        loc: On-chip coordinate
        device: Device object
        simple_print: Whether to use simplified output format
    """
    for noc_id in device.available_nocs:
        display_noc_status_registers(loc, device, noc_id, simple_print=simple_print)


def display_specific_noc_registers(
    loc: OnChipCoordinate, device: Device, reg_names: list[str], noc_id: NocId, simple_print: bool = False
) -> None:
    """
    Display one or more specific NOC registers by name.

    Args:
        loc: On-chip coordinate
        device: Device object
        reg_names: List of register names to display
        noc_id: NOC identifier
        simple_print: Whether to use simplified output format
    """
    # Get the list of valid register names
    register_store = device.get_block(loc).get_register_store(noc_id)
    valid_register_names = get_noc_register_names(register_store)

    # Filter and validate register names
    valid_registers = []
    invalid_registers = []

    for reg_name in reg_names:
        reg_name = reg_name.strip()  # Remove any whitespace
        if not reg_name:  # Skip empty names
            continue

        if reg_name in valid_register_names:
            valid_registers.append(reg_name)
        else:
            invalid_registers.append(reg_name)

    # Report any invalid register names
    if invalid_registers:
        util.ERROR(f"The following register names are invalid for {noc_id.name}: {', '.join(invalid_registers)}")

    # Only display if we found at least one valid register
    if valid_registers:
        register_data = {f"{noc_id.name} Registers": get_noc_registers(device, loc, noc_id, valid_registers)}
        display_grouped_data(register_data, [[f"{noc_id.name} Registers"]], simple_print=simple_print)
    elif not invalid_registers:
        # If no registers were found but none were invalid, it's likely an empty list
        util.ERROR(f"No register names provided for {noc_id.name}")


def display_noc_registers_by_name(
    loc: OnChipCoordinate, device: Device, reg_names: list[str], noc_ids: list[NocId], simple_print: bool = False
) -> None:
    """
    Display registers by name for each NOC whose registers include them, and report the names no NOC has.

    Args:
        loc: On-chip coordinate
        device: Device object
        reg_names: List of register names to display
        noc_ids: NOC identifiers
        simple_print: Whether to use simplified output format
    """
    reg_names = [name for name in reg_names if name]
    if not reg_names:
        util.ERROR("No register names provided")
        return
    unknown_names = reg_names
    for noc_id in noc_ids:
        noc_register_names = get_noc_register_names(device.get_block(loc).get_register_store(noc_id))
        names = [name for name in reg_names if name in noc_register_names]
        if names:
            display_specific_noc_registers(loc, device, names, noc_id, simple_print)
        unknown_names = [name for name in unknown_names if name not in noc_register_names]
    if unknown_names:
        nocs = ", ".join(noc_id.name for noc_id in noc_ids)
        util.ERROR(f"The following register names are invalid for {nocs}: {', '.join(unknown_names)}")


def display_grouped_data(
    data: dict[str, list[tuple[str, int, int]]], grouping: list[list[str]], simple_print: bool = False
) -> None:
    """
    Display grouped data in a formatted way.

    Args:
        data: Dictionary containing the data to display
        grouping: List of groups for display organization
        simple_print: Whether to use simplified output format
    """
    columns = [("Name", ""), ("Address", ""), ("Value", "")]

    # Transform the data to convert integers to hex strings and sort by address
    transformed_data = {}
    for group_name, rows in data.items():
        # Sort by address first (using original int values)
        sorted_rows = sorted(rows, key=lambda x: x[1])  # Sort by address (second element)

        transformed_rows = []
        for row in sorted_rows:
            # Convert each tuple (str, int, int) to (str, str, str) with hex values
            name, addr, value = row
            # Values wider than 32 bits are shown one word per line, lowest address first
            words = [(value >> shift) & 0xFFFFFFFF for shift in range(0, max(value.bit_length(), 1), 32)]
            transformed_row = (name, f"0x{addr:08x}", "\n".join(f"0x{word:08x}" for word in words))
            transformed_rows.append(transformed_row)
        transformed_data[group_name] = transformed_rows

    formatter.display_grouped_data(transformed_data, columns, grouping=grouping, simple_print=simple_print)


###############################################################################
# Main Command Entry
###############################################################################
def run(cmd_text: str, context: Context, ui_state: UIState) -> list[dict[str, str]]:
    """
    Main entry point for the NOC command.

    Args:
        cmd_text: Command text from the user
        context: Command context
        ui_state: UI state object

    Returns:
        Empty list (convention for command handlers)
    """
    dopt = tt_docopt(command_metadata, cmd_text)

    # Parse and validate NOC ID: the NOC given with --noc, or None for each NOC of the device
    noc_id: NocId | None = None
    if dopt.args["--noc"] is not None:
        try:
            noc_id = to_noc_id(dopt.args["--noc"])
        except ValueError:
            noc_id = None
        # to_noc_id also takes "default_noc", which is none of these
        if noc_id not in (NocId.NOC0, NocId.NOC1, NocId.SYSTEM_NOC):
            util.ERROR(f"Invalid NOC identifier: {dopt.args['--noc']}. Must be 0 (NOC0), 1 (NOC1) or 2 (SYSTEM_NOC).")
            return []

    simple_print = dopt.args["--simple"]

    # Iterate over selected devices, locations, and NOC identifiers
    device: Device
    loc: OnChipCoordinate
    for device in dopt.for_each(CommonCommandOptions.Device, context, ui_state):
        # The NOC given with --noc, or else each NOC of the device
        if noc_id is None:
            noc_ids = device.available_nocs
        elif noc_id in device.available_nocs:
            noc_ids = [noc_id]
        else:
            util.ERROR(f"Device {device.id} has no {noc_id.name}.")
            continue
        for loc in dopt.for_each(CommonCommandOptions.Location, context, ui_state, device=device):
            formatter.print_device_header(device, loc)

            if dopt.args["status"] or (not dopt.args["all"] and not dopt.args["register"]):
                if dopt.args["--noc"]:
                    # If a specific NOC ID was specified, only display that one
                    display_noc_status_registers(loc, device, noc_ids[0], simple_print)
                else:
                    # Otherwise, display status for each NOC of the device
                    display_all_noc_status_registers(loc, device, simple_print)
            elif dopt.args["all"]:
                # Display all registers for each NOC of the device
                display_all_noc_registers(loc, device, simple_print)
            elif dopt.args["register"]:
                reg_names = []
                # Populate reg_names from either <reg-names> or <reg-pattern>, depending on the presence of --search
                if dopt.args["--search"] is not None:
                    # Search the registers of each NOC shown: the NOCs of a device can have different registers
                    all_reg_names: set[str] = set()
                    for search_noc_id in noc_ids:
                        register_store = device.get_block(loc).get_register_store(search_noc_id)
                        all_reg_names.update(get_noc_register_names(register_store))
                    # Without --max, search returns the first 10 matches
                    reg_names = search(sorted(all_reg_names), dopt.args["--search"], dopt.args["--max"])
                    if len(reg_names) == 0:
                        print("No matches found.")
                        # Another location, of another block type, can have other registers
                        continue
                else:
                    # Parse the comma-separated register names
                    reg_names_str: str = dopt.args["<reg-names>"]
                    reg_names = [name.strip() for name in reg_names_str.split(",")]

                if dopt.args["--noc"]:
                    # If a specific NOC ID was specified, only display for that one
                    print(f"Displaying registers for {noc_ids[0].name}: {', '.join(reg_names)}")
                    display_specific_noc_registers(loc, device, reg_names, noc_ids[0], simple_print)
                else:
                    # Otherwise, display for each NOC of the device that has the registers
                    display_noc_registers_by_name(loc, device, reg_names, noc_ids, simple_print)

    return []
