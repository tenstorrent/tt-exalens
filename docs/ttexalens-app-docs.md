## burst-read-xy / brxy

### Usage

```
brxy [ <noc-loc> ] [ <addr> ] [ <word-count> ] [ --format=hex32 ] [--sample <N>] [-o <O>...] [ --register-access | --no-register-access ] [-d <device>]
```


### Description

Reads a block of data at <addr> on <noc-loc>, or at the current location when <noc-loc> is omitted.


### Arguments

- `noc-loc`: Optional. X-Y or R,C, or dram channel (e.g. ch3). Defaults to the current noc location when omitted.
- `addr`: Required. Address to read from (omit zero positionals to get a clear error).
- `word-count`: Optional. Number of words to read. Default: 1


### Options

- `--sample` = **\<N\>**: Number of seconds to sample for. [default: 0] (single read)
- `--format` = **\<F\>**: Data format. Options: i8, i16, i32, hex8, hex16, hex32 [default: hex32]
- `-o` = **\<O\>**: Address offset. Optional and repeatable.
- `--register-access`: Read as registers, 4 bytes at a time and without DMA.
- `--no-register-access`: Read in bulk, even outside of L1 and DRAM. If neither is given, access type is decided based on memory map.


### Examples

1 word at 0x0, current noc location
```
brxy 0x0
```
Output:
```
Reading from device 0
1-2 (0,0) : 0x00000000 (4 total bytes)
(l1) : 0x00000000 (4 bytes)
0x00000000:  00001234
```
16 words at 0x0, current noc location
```
brxy 0x0 16
```
Output:
```
Reading from device 0
1-2 (0,0) : 0x00000000 (64 total bytes)
(l1) : 0x00000000 (64 bytes)
0x00000000:  00001234  00001234  00001234  00001234
0x00000010:  00001234  00001234  00001234  00001234
0x00000020:  00001234  00001234  0062a023  ffb112b7
0x00000030:  00828293  00000313  00000393  40638333
```
1 word at 0x0, location 0,0
```
brxy 0,0 0x0
```
Output:
```
Reading from device 0
1-2 (0,0) : 0x00000000 (4 total bytes)
(l1) : 0x00000000 (4 bytes)
0x00000000:  00001234
```
16 words at 0x0, location 0,0
```
brxy 0,0 0x0 16
```
Output:
```
Reading from device 0
1-2 (0,0) : 0x00000000 (64 total bytes)
(l1) : 0x00000000 (64 bytes)
0x00000000:  00001234  00001234  00001234  00001234
0x00000010:  00001234  00001234  00001234  00001234
0x00000020:  00001234  00001234  0062a023  ffb112b7
0x00000030:  00828293  00000313  00000393  40638333
```
32 words, i8 format
```
brxy 0,0 0x0 32 --format i8
```
Output:
```
Reading from device 0
1-2 (0,0) : 0x00000000 (128 total bytes)
(l1) : 0x00000000 (128 bytes)
0x00000000:  52   18   0    0  52   18   0   0  52   18   0    0    52   18   0    0
0x00000010:  52   18   0    0  52   18   0   0  52   18   0    0    52   18   0    0
0x00000020:  52   18   0    0  52   18   0   0  35   160  98   0    183  18   177  255
0x00000030:  147  130  130  0  19   3    0   0  147  3    0    0    51   131  99   64
0x00000040:  19   83   67   0  35   160  98  0  183  18   177  255  147  130  194  0
0x00000050:  19   3    16   0  35   160  98  0  183  18   177  255  147  130  2    1
0x00000060:  19   3    0    4  35   160  98  0  183  18   177  255  147  130  66   1
0x00000070:  19   3    128  0  147  3    16  0  3    174  2    0    3    174  2    0
```
Sample for 5 seconds
```
brxy 0,0 0x0 32 --format i8 --sample 5
```
Output:
```
Reading from device 0
Sampling for 0.15625 seconds...
1-2 (0,0) (l1) 0x00000000 (0) => 0x00001234 (4660) - 17101 times
Sampling for 0.15625 seconds...
1-2 (0,0) (l1) 0x00000004 (4) => 0x00001234 (4660) - 17308 times
Sampling for 0.15625 seconds...
1-2 (0,0) (l1) 0x00000008 (8) => 0x00001234 (4660) - 17378 times
Sampling for 0.15625 seconds...
1-2 (0,0) (l1) 0x0000000c (12) => 0x00001234 (4660) - 17326 times
Sampling for 0.15625 seconds...
1-2 (0,0) (l1) 0x00000010 (16) => 0x00001234 (4660) - 17100 times
Sampling for 0.15625 seconds...
1-2 (0,0) (l1) 0x00000014 (20) => 0x00001234 (4660) - 17526 times
Sampling for 0.15625 seconds...
1-2 (0,0) (l1) 0x00000018 (24) => 0x00001234 (4660) - 17384 times
Sampling for 0.15625 seconds...
1-2 (0,0) (l1) 0x0000001c (28) => 0x00001234 (4660) - 17653 times
Sampling for 0.15625 seconds...
1-2 (0,0) (l1) 0x00000020 (32) => 0x00001234 (4660) - 17432 times
Sampling for 0.15625 seconds...
...
```
16 words at 0x0, dram channel 0
```
brxy ch0 0x0 16
```
Output:
```
Reading from device 0
0-0 (d0,0) : 0x00000000 (64 total bytes)
(dram_bank) : 0x00000000 (64 bytes)
0x00000000:  54114041  55451555  4455125d  55555455
0x00000010:  54535555  10555555  5555505d  50555e55
0x00000020:  75252075  75055755  356f6e55  507f7515
0x00000030:  55551155  70553475  755f3455  443f5555
```
16 words at 0x0, location 0,0, 4 bytes at a time
```
brxy 0,0 0x0 16 --register-access
```
Output:
```
Reading from device 0
1-2 (0,0) : 0x00000000 (64 total bytes)
(l1) : 0x00000000 (64 bytes)
0x00000000:  00001234  00001234  00001234  00001234
0x00000010:  00001234  00001234  00001234  00001234
0x00000020:  00001234  00001234  0062a023  ffb112b7
0x00000030:  00828293  00000313  00000393  40638333
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.






## bt

### Usage

```
callstack <elf-files> [-o <offsets>] [-r <risc>] [-m <max-depth>] [-d <device>] [-l <loc>] [--neo <neo-id>]
```


### Description

Prints callstack using provided elf for a given RiscV core.


### Arguments

- `<elf-files>`: Paths to the elf files to be used for callstack, comma separated.


### Options

- `-o` = **\<offsets\>**: List of offsets for each elf file, comma separated.
- `-r` = **\<risc\>**: RiscV name (e.g. brisc, triscs0, triscs1, triscs2, erisc). [default: first risc]
- `-m` = **\<max-depth\>**: Maximum depth of callstack. [Default: 100]


### Examples

Command:
```
callstack build/riscv-src/wormhole/sample.debug.brisc.elf -r brisc
```
Output:
```
Location: 1-2 (0,0), core: brisc
  #0 0x00000244 in main () at /localdev/adjordjevic/work/tt-exalens/riscv-src/sample.cc 42:22
```
Command:
```
callstack build/riscv-src/wormhole/sample.debug.brisc.elf -r trisc0 --neo 1
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--neo, --neo` = **\<neo-id\>**: NEO to address inside the block at the location: a NEO id, or None. Defaults to the current NEO.






## debug-bus / dbus

### Usage

```
debug-bus list-signals [-d <device>] [-l <loc>] [--neo <neo-id>] [--search <pattern>] [--max <max-sigs>] [-s]
debug-bus list-groups [-d <device>] [-l <loc>] [--neo <neo-id>] [--search <pattern>] [--max <max-groups>] [-s]
debug-bus group <group-name> <l1-address> [--samples <num>] [--sampling-interval <cycles>] [--search <pattern>] [--max <max-sigs>] [-d <device>] [-l <loc>] [--neo <neo-id>] [-s]
debug-bus <signals> [-d <device>] [-l <loc>] [--neo <neo-id>] [-s]
```


### Description

Commands for RISC-V debugging:
- list-signals:    List all predefined debug bus signal names.
--search:    Search for signals by pattern (wildcard format)
--max:       Limit number of results
- list-groups:   List all debug bus signal groups.
--search:    Search for groups by pattern (wildcard format)
--max:       Limit number of results
- group <group-name> <l1-address>:   List all signals in group using L1 sampling
--search:    Search for signals by pattern (wildcard format)
--samples:   Number of samples
--sampling-interval: Delay between samples
<l1-address>:      Byte address in L1 memory for L1 sampling mode (must be 16-byte aligned).
Enables L1 sampling: signal(s) are captured as 128-bit words to L1 memory at the given address
instead of direct 32-bit register read. Each sample uses 16 bytes. All samples must fit in the first 1 MiB (0x0 - 0xFFFFF).
- [<signals>]:   List of signals described by signal name or signal description.
<signal-description>: {DaisyId,RDSel,SigSel,Mask}
- DaisyId   - daisy chain identifier
- RDSel     - select 32bit data in 128bit register (values 0-3)
- SigSel    - select 128bit register
- Mask      - 32bit mask for significant bits (optional)


### Options

- `-s,` = **--simple**: Print simple output.
- `--search` = **\<pattern\>**: Search for signals by pattern (in wildcard format).
- `--max` = **\<max-sigs\>**: Limit --search output (default: 10, use --max "all" to print all matches). [default: 10].
- `--samples` = **\<num\>**: (L1 sampling only) Number of 128-bit samples to capture. [default: 1]
- `--sampling-interval` = **\<cycles\>**: (L1 sampling only, if --samples > 1) Delay in clock cycles between samples. Must be 2-256.[ default: 2]


### Examples

List up to 10 predefined debug bus signals (default max)
```
debug-bus list-signals
```
Output:
```
There are matches remaining. To see more results, increase the --max value.
=== Device 0 - location 0,0)
                                 Signals
╭──────────────────────────┬────────────────────────────────────┬───────╮
│ Group                    │ Name                               │ Value │
├──────────────────────────┼────────────────────────────────────┼───────┤
│ adcs0_unpacker0_channel0 │ adcs0_unpacker0_channel0_w_counter │ 0x0   │
│ adcs0_unpacker0_channel0 │ adcs0_unpacker0_channel0_w_cr      │ 0x0   │
│ adcs0_unpacker0_channel0 │ adcs0_unpacker0_channel0_x_counter │ 0x0   │
│ adcs0_unpacker0_channel0 │ adcs0_unpacker0_channel0_x_cr/0    │ 0x0   │
│ adcs0_unpacker0_channel0 │ adcs0_unpacker0_channel0_x_cr/1    │ 0x0   │
│ adcs0_unpacker0_channel0 │ adcs0_unpacker0_channel0_y_counter │ 0x0   │
│ adcs0_unpacker0_channel0 │ adcs0_unpacker0_channel0_y_cr      │ 0x0   │
│ adcs0_unpacker0_channel0 │ adcs0_unpacker0_channel0_z_counter │ 0x0   │
│ adcs0_unpacker0_channel0 │ adcs0_unpacker0_channel0_z_cr      │ 0x0   │
│ adcs0_unpacker0_channel1 │ adcs0_unpacker0_channel1_w_counter │ 0x0   │
╰──────────────────────────┴────────────────────────────────────┴───────╯

```
List all predefined debug bus signals
```
debug-bus list-signals --max all
```
Output:
```
=== Device 0 - location 0,0)
                                                     Signals
╭───────────────────────────────┬───────────────────────────────────────────────────────────────────┬────────────╮
│ Group                         │ Name                                                              │ Value      │
├───────────────────────────────┼───────────────────────────────────────────────────────────────────┼────────────┤
│                               │ rwc_i_dest_target_reg_cfg_math_offset/0                           │ 0x0        │
│                               │ rwc_i_dest_target_reg_cfg_math_offset/1                           │ 0x0        │
│                               │ rwc_i_dest_target_reg_cfg_math_offset/2                           │ False      │
│                               │ trisc0_pc_buffer_next_cmd_fifo_data/0                             │ 0x17f      │
│                               │ trisc0_pc_buffer_next_cmd_fifo_data/1                             │ 0x78c0fb   │
│                               │ trisc1_pc_buffer_next_cmd_fifo_data/0                             │ 0x561c6b   │
│                               │ trisc1_pc_buffer_next_cmd_fifo_data/1                             │ 0x15e      │
│                               │ trisc2_pc_buffer_next_cmd_fifo_data/0                             │ 0x7d813a   │
│                               │ trisc2_pc_buffer_next_cmd_fifo_data/1                             │ 0x1bd      │
│ adcs0_unpacker0_channel0      │ adcs0_unpacker0_channel0_w_counter                                │ 0x0        │
│ adcs0_unpacker0_channel0      │ adcs0_unpacker0_channel0_w_cr                                     │ 0x0        │
│ adcs0_unpacker0_channel0      │ adcs0_unpacker0_channel0_x_counter                                │ 0x0        │
│ adcs0_unpacker0_channel0      │ adcs0_unpacker0_channel0_x_cr/0                                   │ 0x0        │
│ adcs0_unpacker0_channel0      │ adcs0_unpacker0_channel0_x_cr/1                                   │ 0x0        │
│ adcs0_unpacker0_channel0      │ adcs0_unpacker0_channel0_y_counter                                │ 0x0        │
...
```
List up to 5 signals whose names contain 'pc'
```
debug-bus list-signals --search *pc* --max 5
```
Output:
```
There are matches remaining. To see more results, increase the --max value.
=== Device 0 - location 0,0)
                        Signals
╭────────────────┬───────────────────────┬────────────╮
│ Group          │ Name                  │ Value      │
├────────────────┼───────────────────────┼────────────┤
│ brisc_group_a  │ brisc_dbg_obs_cmt_pc  │ 0x240      │
│ brisc_group_a  │ brisc_pc              │ 0x248      │
│ brisc_group_b  │ brisc_id_ex_pc        │ 0x24c      │
│ ncrisc_group_a │ ncrisc_dbg_obs_cmt_pc │ 0x32951492 │
│ ncrisc_group_b │ ncrisc_id_ex_pc       │ 0x3a2b1c3f │
╰────────────────┴───────────────────────┴────────────╯

```
List all debug bus signal groups
```
debug-bus list-groups
```
Output:
```
There are matches remaining. To see more results, increase the --max value.
=== Device 0 - location 0,0 - Signal Groups ===
             Groups
╭───────────────────────────────╮
│ Group Name                    │
├───────────────────────────────┤
│ adcs0_unpacker0_channel0      │
│ adcs0_unpacker0_channel1      │
│ adcs0_unpacker1_channel0      │
│ adcs0_unpacker1_channel1      │
│ adcs2_packers_channel0        │
│ adcs2_packers_channel1        │
│ adcs_srca_srcb_access_control │
│ brisc_group_a                 │
│ brisc_group_b                 │
│ brisc_group_c                 │
╰───────────────────────────────╯

```
List groups whose names match pattern 'brisc'
```
debug-bus list-groups --search brisc*
```
Output:
```
=== Device 0 - location 0,0 - Signal Groups ===
     Groups
╭───────────────╮
│ Group Name    │
├───────────────┤
│ brisc_group_a │
│ brisc_group_b │
│ brisc_group_c │
╰───────────────╯

```
List all signals in group 'brisc_group_a' using L1 sampling, 4 samples, 10 cycles interval
```
debug-bus group brisc_group_a 0x1000 --samples 4 --sampling-interval 10
```
Output:
```
=== Device 0 - location 0,0 - Group: brisc_group_a ===
                                brisc_group_a
╭────────────────────────┬──────────────────────────────────────────────────╮
│ Name                   │ Value                                            │
├────────────────────────┼──────────────────────────────────────────────────┤
│ brisc_dbg_obs_cmt_pc   │ [0x244, 0x24c, 0x25c, 0x244]                     │
│ brisc_dbg_obs_cmt_vld  │ [False, True, False, False]                      │
│ brisc_dbg_obs_mem_addr │ [0x3fb00fe8, 0x3fb00fe8, 0x3fb00fe8, 0x3fb00fe8] │
│ brisc_dbg_obs_mem_rden │ [False, False, False, False]                     │
│ brisc_i_instrn         │ [0x0, 0xf707b3, 0x0, 0x0]                        │
│ brisc_i_instrn_req_rtr │ [True, True, True, True]                         │
│ brisc_i_instrn_vld     │ [False, True, False, False]                      │
│ brisc_o_instrn_addr    │ [0x24c, 0x254, 0x260, 0x24c]                     │
│ brisc_o_instrn_req     │ [False, False, False, False]                     │
│ brisc_pc               │ [0x244, 0x24c, 0x25c, 0x244]                     │
╰────────────────────────┴──────────────────────────────────────────────────╯

```
List all signals in group 'brisc_group_a' that ends with 'pc' using L1 sampling
```
debug-bus group brisc_group_a 0x1000 --search *pc
```
Output:
```
=== Device 0 - location 0,0 - Group: brisc_group_a ===
         brisc_group_a
╭──────────────────────┬───────╮
│ Name                 │ Value │
├──────────────────────┼───────┤
│ brisc_dbg_obs_cmt_pc │ 0x254 │
│ brisc_pc             │ 0x254 │
╰──────────────────────┴───────╯

```
Print values for trisc0_pc and trisc1_pc
```
debug-bus trisc0_pc,trisc1_pc
```
Output:
```
device:0 loc:1-2 (0,0)  trisc0_pc: 0x6000
device:0 loc:1-2 (0,0)  trisc1_pc: 0xa000
```
Print value for a custom signal and trisc2_pc
```
debug-bus {7,0,12,0x3ffffff},trisc2_pc
```
Output:
```
device:0 loc:1-2 (0,0)  Daisy:7; Rd Sel:0; Sig Sel:12; Mask:0x3ffffff: 0x6000
device:0 loc:1-2 (0,0)  trisc2_pc: 0xe000
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--neo, --neo` = **\<neo-id\>**: NEO to address inside the block at the location: a NEO id, or None. Defaults to the current NEO.






## device / d

### Usage

```
device [-d <device-id>] [<axis-coordinate> [<cell-contents>]] [--no-legend]
```


### Description

Shows a device summary. When no argument is supplied, shows the status of the RISC-V for all devices.


### Options

- `-d` = **\<device-id\>**: ID of the device [default: all]
- `axis-coordinate`: Coordinate system for the axis [default: logical-tensix] Supported: noc0, noc1, translated, die, logical-tensix, logical-eth, logical-dram
- `cell-contents`: A comma separated list of the cell contents [default: riscv] Supported: riscv - show the status of the RISC-V ('R': running, '-': in reset), or block type if there are no RISC-V cores block - show the type of the block at that coordinate logical, noc0, noc1, translated, die - show coordinate noc0_id - show the NOC0 node ID (x-y) for the block noc1_id - show the NOC1 node ID (x-y) for the block noc0_logical_id - show the NOC0 logical node ID (x-y) for the block noc1_logical_id - show the NOC1 logical node ID (x-y) for the block


### Examples

Shows the status of the RISC-V for all devices
```
device
```
Output:
```

Legend:
  Axis coordinates: logical-tensix
  Cell contents: riscv
    riscv - show the status of the RISC-V ('R': running, '-': in reset)
  Colors:
    functional_workers

==== Device 0 [n300 / local] (Unique ID: 0x261832091)
    00     01     02     03     04     05     06     07
00  R----  -----  -----  -----  -----  -----  -----  -----
01  -----  -----  -----  -----  -----  -----  -----  -----
02  -----  -----  -----  -----  -----  -----  -----  -----
03  -----  -----  -----  -----  -----  -----  -----  -----
04  -----  -----  -----  -----  -----  -----  -----  -----
05  -----  -----  -----  -----  -----  -----  -----  -----
06  -----  -----  -----  -----  -----  -----  -----  -----
07  -----  -----  -----  -----  -----  -----  -----  -----
==== Device 1 [n300 / remote(0)] (Unique ID: 0x361832091)
    00     01     02     03     04     05     06     07
...
```
Shows the status of the RISC-V on noc0 axis for all devices
```
device noc0
```
Output:
```

Legend:
  Axis coordinates: noc0
  Cell contents: riscv
    riscv - show the status of the RISC-V ('R': running, '-': in reset)
  Colors:
    functional_workers
    eth
    harvested_eth
    arc
    dram
    harvested_dram
    pcie
    router_only
    harvested_workers
    security
    l2cpu

==== Device 0 [n300 / local] (Unique ID: 0x261832091)
    00           01     02     03     04     05    06     07     08     09
...
```
Shows noc0 coordinates on logical tensix axis for all devices
```
device logical-tensix noc0
```
Output:
```

Legend:
  Axis coordinates: logical-tensix
  Cell contents: noc0
  Colors:
    functional_workers

==== Device 0 [n300 / local] (Unique ID: 0x261832091)
    00    01    02    03    04    05    06    07
00  1-2   2-2   3-2   4-2   6-2   7-2   8-2   9-2
01  1-3   2-3   3-3   4-3   6-3   7-3   8-3   9-3
02  1-4   2-4   3-4   4-4   6-4   7-4   8-4   9-4
03  1-5   2-5   3-5   4-5   6-5   7-5   8-5   9-5
04  1-7   2-7   3-7   4-7   6-7   7-7   8-7   9-7
05  1-8   2-8   3-8   4-8   6-8   7-8   8-8   9-8
06  1-9   2-9   3-9   4-9   6-9   7-9   8-9   9-9
07  1-10  2-10  3-10  4-10  6-10  7-10  8-10  9-10
==== Device 1 [n300 / remote(0)] (Unique ID: 0x361832091)
    00    01    02    03    04    05    06    07
00  1-1   2-1   3-1   4-1   6-1   7-1   8-1   9-1
...
```
Shows the block type in noc0 axis for all devices without legend
```
device noc0 block --no-legend
```
Output:
```
==== Device 0 [n300 / local] (Unique ID: 0x261832091)
    00           01                  02                  03                  04                  05    06                  07     ...
00  dram         eth                 eth                 eth                 eth                 dram  eth                 eth    ...
01  dram         harvested_workers   harvested_workers   harvested_workers   harvested_workers   dram  harvested_workers   harvest...
02  router_only  functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
03  pcie         functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
04  router_only  functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
05  dram         functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
06  dram         eth                 eth                 eth                 eth                 dram  eth                 eth    ...
07  dram         functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
08  router_only  functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
09  router_only  functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
10  arc          functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
11  dram         harvested_workers   harvested_workers   harvested_workers   harvested_workers   dram  harvested_workers   harvest...
==== Device 1 [n300 / remote(0)] (Unique ID: 0x361832091)
    00           01                  02                  03                  04                  05    06                  07     ...
00  dram         eth                 eth                 eth                 eth                 dram  eth                 eth    ...
01  dram         functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
02  router_only  functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
03  pcie         functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
...
```
Shows the status of the RISC-V on die axis for device 0
```
device -d 0 die
```
Output:
```

Legend:
  Axis coordinates: die
  Cell contents: riscv
    riscv - show the status of the RISC-V ('R': running, '-': in reset)
  Colors:
    functional_workers
    eth
    harvested_eth
    arc
    dram
    harvested_dram
    pcie
    router_only
    harvested_workers
    security
    l2cpu

==== Device 0 [n300 / local] (Unique ID: 0x261832091)
    00           01     02     03     04     05     06     07     08     09
...
```
Shows noc0 coordinates on logical dram axis for device 0
```
device -d 0 logical-dram noc0
```
Output:
```

Legend:
  Axis coordinates: logical-dram
  Cell contents: noc0
  Colors:
    dram

==== Device 0 [n300 / local] (Unique ID: 0x261832091)
    00    01   02    03    04   05
00  0-0   0-5  5-0   5-2   5-3  5-5
01  0-1   0-6  5-1   5-9   5-4  5-6
02  0-11  0-7  5-11  5-10  5-8  5-7
```
Shows the block type on noc0 axis for device 0 without legend
```
device -d 0 noc0 block --no-legend
```
Output:
```
==== Device 0 [n300 / local] (Unique ID: 0x261832091)
    00           01                  02                  03                  04                  05    06                  07     ...
00  dram         eth                 eth                 eth                 eth                 dram  eth                 eth    ...
01  dram         harvested_workers   harvested_workers   harvested_workers   harvested_workers   dram  harvested_workers   harvest...
02  router_only  functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
03  pcie         functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
04  router_only  functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
05  dram         functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
06  dram         eth                 eth                 eth                 eth                 dram  eth                 eth    ...
07  dram         functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
08  router_only  functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
09  router_only  functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
10  arc          functional_workers  functional_workers  functional_workers  functional_workers  dram  functional_workers  functio...
11  dram         harvested_workers   harvested_workers   harvested_workers   harvested_workers   dram  harvested_workers   harvest...
```






## overlay

### Usage

```
dump-overlay-state [--counters] [--cmdbuf] [--errors] [--wdt] [--debug] [--clint] [--plic] [--cores <cores>] [ -d <device> ] [ -l <loc> ] [ -v ]
```


### Description

Dumps Quasar overlay state at the given location and device, grouped by logical block.
With no group flag, all groups are dumped; multiple group flags may be combined to dump a subset.


### Options

- `--counters`: Dump LLK tile counters (DFB credits / flow control).
- `--cmdbuf`: Dump ROCC command-buffer descriptors (in-flight NOC transfers).
- `--errors`: Dump bus error units (latched fault cause / address).
- `--wdt`: Dump watchdog timers (hang detection).
- `--debug`: Dump RISC-V debug module state (halt / abstract / system bus).
- `--clint`: Dump CLINT (per-core software interrupt + timer compare).
- `--plic`: Dump PLIC (interrupt priorities / pending / enables).
- `--cores` = **\<cores\>**: Comma-separated core indices for the per-core groups (e.g. 0,3,5). Default: all cores.


### Examples

all groups, current device/core
```
dump-overlay-state
```
Output:
```
Device 0 at location 1-2 (0,0) does not have an overlay block.
```
same (short name)
```
overlay
```
Output:
```
Device 0 at location 1-2 (0,0) does not have an overlay block.
```
only ROCC command buffers
```
overlay --cmdbuf
```
Output:
```
Device 0 at location 1-2 (0,0) does not have an overlay block.
```
bus errors + watchdogs together
```
overlay --errors --wdt
```
Output:
```
Device 0 at location 1-2 (0,0) does not have an overlay block.
```
LLK counters incl. read-mirrors/thresholds
```
overlay --counters -v
```
Output:
```
Device 0 at location 1-2 (0,0) does not have an overlay block.
```
command buffers for cores 0, 3, 5 only
```
overlay --cmdbuf --cores 0,3,5
```
Output:
```
Device 0 at location 1-2 (0,0) does not have an overlay block.
```
debug module at location 1,1
```
overlay --debug -l 1,1
```
Output:
```
Device 0 at location 2-3 (1,1) does not have an overlay block.
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--verbose, -v`: Execute command with verbose output. [default: False]






## tensix

### Usage

```
dump-tensix-state [ <group> ] [ -d <device> ] [ -l <loc> ] [ --neo <neo-id> ] [ -v ] [ -t <thread-id> ] [ -a <l1-address> ]
```


### Description

Prints the tensix state group of the given name, at the specified location and device.


### Options

- `group`: Tensix state group to dump. Options: [all, alu, pack, unpack, gpr, rwc, adc, bfd, addr_mod, dest, src, sfpu, global]. Groups bfd, addr_mod, dest, src, sfpu and global are available only on Quasar.
- `-t` = **\<thread-id\>**: Thread IDs, comma separated. Default: all threads (only for gpr group)
- `-a` = **\<l1-address\>**: L1 address to save group data. Only used for RWC and ADC groups.


### Examples

Prints tensix state for current device and core
```
tensix
```
Output:
```
Tensix registers for location 0,0 on device 0
ALU
┌───────────────────┬──────────────────────────┐
│ ALU CONFIG        │ VALUES                   │
├───────────────────┼──────────────────────────┤
│ Fpu_srnd_en       │ False                    │
│ Gasket_srnd_en    │ False                    │
│ Packer_srnd_en    │ False                    │
│ Padding           │ 0                        │
│ GS_LF             │ False                    │
│ Bfp8_HF           │ False                    │
│ SrcAUnsigned      │ False                    │
│ SrcBUnsigned      │ False                    │
│ Format_SrcA       │ TensixDataFormat.Float32 │
│ Format_SrcB       │ TensixDataFormat.Float32 │
│ Format_Dstacc     │ TensixDataFormat.Float32 │
│ Fp32_enabled      │ False                    │
│ SFPU_Fp32_enabled │ False                    │
│ INT8_math_enabled │ False                    │
└───────────────────┴──────────────────────────┘
...
```
Prints tensix state for current device and core using L1 address 0x0 for RWC and ADC groups
```
tensix -a 0x0
```
Output:
```
Tensix registers for location 0,0 on device 0
ALU
┌───────────────────┬──────────────────────────┐
│ ALU CONFIG        │ VALUES                   │
├───────────────────┼──────────────────────────┤
│ Fpu_srnd_en       │ False                    │
│ Gasket_srnd_en    │ False                    │
│ Packer_srnd_en    │ False                    │
│ Padding           │ 0                        │
│ GS_LF             │ False                    │
│ Bfp8_HF           │ False                    │
│ SrcAUnsigned      │ False                    │
│ SrcBUnsigned      │ False                    │
│ Format_SrcA       │ TensixDataFormat.Float32 │
│ Format_SrcB       │ TensixDataFormat.Float32 │
│ Format_Dstacc     │ TensixDataFormat.Float32 │
│ Fp32_enabled      │ False                    │
│ SFPU_Fp32_enabled │ False                    │
│ INT8_math_enabled │ False                    │
└───────────────────┴──────────────────────────┘
...
```
Prints tensix state for device with id 0 and current core
```
tensix -d 0
```
Output:
```
Tensix registers for location 0,0 on device 0
ALU
┌───────────────────┬──────────────────────────┐
│ ALU CONFIG        │ VALUES                   │
├───────────────────┼──────────────────────────┤
│ Fpu_srnd_en       │ False                    │
│ Gasket_srnd_en    │ False                    │
│ Packer_srnd_en    │ False                    │
│ Padding           │ 0                        │
│ GS_LF             │ False                    │
│ Bfp8_HF           │ False                    │
│ SrcAUnsigned      │ False                    │
│ SrcBUnsigned      │ False                    │
│ Format_SrcA       │ TensixDataFormat.Float32 │
│ Format_SrcB       │ TensixDataFormat.Float32 │
│ Format_Dstacc     │ TensixDataFormat.Float32 │
│ Fp32_enabled      │ False                    │
│ SFPU_Fp32_enabled │ False                    │
│ INT8_math_enabled │ False                    │
└───────────────────┴──────────────────────────┘
...
```
Prints tensix state for current device and core at location 0,0
```
tensix -l 0,0
```
Output:
```
Tensix registers for location 0,0 on device 0
ALU
┌───────────────────┬──────────────────────────┐
│ ALU CONFIG        │ VALUES                   │
├───────────────────┼──────────────────────────┤
│ Fpu_srnd_en       │ False                    │
│ Gasket_srnd_en    │ False                    │
│ Packer_srnd_en    │ False                    │
│ Padding           │ 0                        │
│ GS_LF             │ False                    │
│ Bfp8_HF           │ False                    │
│ SrcAUnsigned      │ False                    │
│ SrcBUnsigned      │ False                    │
│ Format_SrcA       │ TensixDataFormat.Float32 │
│ Format_SrcB       │ TensixDataFormat.Float32 │
│ Format_Dstacc     │ TensixDataFormat.Float32 │
│ Fp32_enabled      │ False                    │
│ SFPU_Fp32_enabled │ False                    │
│ INT8_math_enabled │ False                    │
└───────────────────┴──────────────────────────┘
...
```
Prints tensix state for current device and core
```
tensix all
```
Output:
```
Tensix registers for location 0,0 on device 0
ALU
┌───────────────────┬──────────────────────────┐
│ ALU CONFIG        │ VALUES                   │
├───────────────────┼──────────────────────────┤
│ Fpu_srnd_en       │ False                    │
│ Gasket_srnd_en    │ False                    │
│ Packer_srnd_en    │ False                    │
│ Padding           │ 0                        │
│ GS_LF             │ False                    │
│ Bfp8_HF           │ False                    │
│ SrcAUnsigned      │ False                    │
│ SrcBUnsigned      │ False                    │
│ Format_SrcA       │ TensixDataFormat.Float32 │
│ Format_SrcB       │ TensixDataFormat.Float32 │
│ Format_Dstacc     │ TensixDataFormat.Float32 │
│ Fp32_enabled      │ False                    │
│ SFPU_Fp32_enabled │ False                    │
│ INT8_math_enabled │ False                    │
└───────────────────┴──────────────────────────┘
...
```
Prints alu configuration registers for current device and core
```
tensix alu
```
Output:
```
Tensix registers for location 0,0 on device 0
ALU
┌───────────────────┬──────────────────────────┐
│ ALU CONFIG        │ VALUES                   │
├───────────────────┼──────────────────────────┤
│ Fpu_srnd_en       │ False                    │
│ Gasket_srnd_en    │ False                    │
│ Packer_srnd_en    │ False                    │
│ Padding           │ 0                        │
│ GS_LF             │ False                    │
│ Bfp8_HF           │ False                    │
│ SrcAUnsigned      │ False                    │
│ SrcBUnsigned      │ False                    │
│ Format_SrcA       │ TensixDataFormat.Float32 │
│ Format_SrcB       │ TensixDataFormat.Float32 │
│ Format_Dstacc     │ TensixDataFormat.Float32 │
│ Fp32_enabled      │ False                    │
│ SFPU_Fp32_enabled │ False                    │
│ INT8_math_enabled │ False                    │
└───────────────────┴──────────────────────────┘
```
Prints packer's configuration registers for current device and core
```
tensix pack
```
Output:
```
Tensix registers for location 0,0 on device 0
PACKER
┌──────────────────────────┬──────────────┬──────────────┬──────────────┬──────────────┐
│ COUNTERS                 │ REG_ID = 1   │ REG_ID = 2   │ REG_ID = 3   │ REG_ID = 4   │
├──────────────────────────┼──────────────┼──────────────┼──────────────┼──────────────┤
│ pack_per_xy_plane        │ 0            │ 0            │ 0            │ 0            │
│ pack_reads_per_xy_plane  │ 0            │ 0            │ 0            │ 0            │
│ pack_xys_per_til         │ 0            │ 0            │ 0            │ 0            │
│ pack_yz_transposed       │ False        │ False        │ False        │ False        │
│ pack_per_xy_plane_offset │ 0            │ 0            │ 0            │ 0            │
└──────────────────────────┴──────────────┴──────────────┴──────────────┴──────────────┘
┌────────────────────────────────────┬──────────────────────────┬──────────────────────────┬──────────────────────────┬───────────...
│ PACK CONFIG                        │ REG_ID = 1               │ REG_ID = 2               │ REG_ID = 3               │ REG_ID = 4...
├────────────────────────────────────┼──────────────────────────┼──────────────────────────┼──────────────────────────┼───────────...
│ row_ptr_section_size               │ 0                        │ 0                        │ 0                        │ 0         ...
│ exp_section_size                   │ 0                        │ 0                        │ 0                        │ 0         ...
│ l1_dest_addr                       │ 0x0                      │ 0x0                      │ 0x0                      │ 0x0       ...
│ uncompress                         │ False                    │ False                    │ False                    │ False     ...
│ add_l1_dest_addr_offset            │ False                    │ False                    │ False                    │ False     ...
│ reserved_0                         │ 0                        │ 0                        │ 0                        │ 0         ...
...
```
Prints unpacker's configuration registers for current device and core
```
tensix unpack
```
Output:
```
Tensix registers for location 0,0 on device 0
UNPACKER
┌─────────────────────────┬──────────────────────────┬──────────────────────────┐   ┌────────────────────┬────────────────────────...
│ UNPACK CONFIG           │ REG_ID = 1               │ REG_ID = 2               │   │ TILE DESCRIPTOR    │ REG_ID = 1             ...
├─────────────────────────┼──────────────────────────┼──────────────────────────┤   ├────────────────────┼────────────────────────...
│ out_data_format         │ TensixDataFormat.Float32 │ TensixDataFormat.Float32 │   │ in_data_format     │ TensixDataFormat.Float3...
│ throttle_mode           │ 0                        │ 0                        │   │ uncompressed       │ False                  ...
│ context_count           │ 0                        │ 0                        │   │ reserved_0         │ 0                      ...
│ haloize_mode            │ 0                        │ 0                        │   │ blobs_per_xy_plane │ 0                      ...
│ tileize_mode            │ 0                        │ 0                        │   │ reserved_1         │ 0                      ...
│ unpack_src_reg_set_upd  │ False                    │ False                    │   │ x_dim              │ 0                      ...
│ unpack_if_sel           │ False                    │ False                    │   │ y_dim              │ 0                      ...
│ upsample_rate           │ 0                        │ 0                        │   │ z_dim              │ 0                      ...
│ reserved_1              │ 0                        │ 0                        │   │ w_dim              │ 0                      ...
│ upsample_and_interleave │ False                    │ False                    │   │ blobs_y_start      │ 0                      ...
│ shift_amount            │ 0                        │ 0                        │   │ digest_type        │ 0                      ...
│ uncompress_cntx0_3      │ 0                        │ 0                        │   │ digest_size        │ 0                      ...
│ unpack_if_sel_cntx0_3   │ 0                        │ 0                        │   └────────────────────┴────────────────────────...
│ force_shared_exp        │ False                    │ False                    │                                                 ...
│ reserved_2              │ 0                        │ 0                        │                                                 ...
...
```
Prints general purpose registers for current device and core
```
tensix gpr
```
Output:
```
Tensix registers for location 0,0 on device 0
GPR
┌─────────────────────────────┬──────────────┐   ┌──────────────────────────┬────────────┐   ┌─────────────────────┬──────────────...
│ Thread 0                    │ Values       │   │ Thread 1                 │ Values     │   │ Thread 2            │ Values       ...
├─────────────────────────────┼──────────────┤   ├──────────────────────────┼────────────┤   ├─────────────────────┼──────────────...
│ zero                        │ 285164287    │   │ zero                     │ 3880950223 │   │ zero                │ 2897188730   ...
│ dbg_reserved                │ 3414040523   │   │ dbg_reserved             │ 4044108104 │   │ dbg_reserved        │ 2164203974   ...
│ dbg_msg                     │ 4753929      │   │ dbg_msg                  │ 163997888  │   │ dbg_msg             │ 1158676034   ...
│ dbg_ckid                    │ 1482752176   │   │ dbg_ckid                 │ 3362107486 │   │ dbg_ckid            │ 538508278    ...
│ operand_base_addr           │ 0x7c08de32   │   │ perf_dbus_cntl           │ 2203916353 │   │ dest_offset_lo      │ 2598585506   ...
│ operand_offset_addr         │ 0xa37e0823   │   │ perf_mem_dump_cntl_clear │ 556570113  │   │ gpr_5               │ 1497579271   ...
│ gpr_6                       │ 3745942921   │   │ perf_mem_dump_cntl_set   │ 1407459502 │   │ gpr_6               │ 240942339    ...
│ gpr_7                       │ 3458294048   │   │ perf_cnt_start           │ 3125546662 │   │ gpr_7               │ 2669755383   ...
│ zero_0                      │ 1220805684   │   │ perf_cnt_stop            │ 2953036999 │   │ dest_offset_hi      │ 3080291429   ...
│ zero_1                      │ 537528324    │   │ perf_epoch_base_addr     │ 0xcb7f0bac │   │ gpr_9               │ 2851332583   ...
│ zero_2                      │ 2336598402   │   │ perf_epoch_offset        │ 2290295791 │   │ gpr_10              │ 1421275645   ...
│ zero_3                      │ 813354776    │   │ gpr_11                   │ 2454041245 │   │ gpr_11              │ 2368976958   ...
│ tmp0                        │ 1606902117   │   │ gpr_12                   │ 1783725703 │   │ output_addr         │ 0x8480121c   ...
│ tmp1                        │ 5833835      │   │ gpr_13                   │ 2735901599 │   │ gpr_13              │ 4077400479   ...
│ tile_size                   │ 4201271044   │   │ gpr_14                   │ 4067168315 │   │ gpr_14              │ 2046501369   ...
...
```
Prints all general purpose registers for current device and core
```
tensix gpr -v
```
Output:
```
Tensix registers for location 0,0 on device 0
GPR
┌─────────────────────────────┬──────────────┐   ┌──────────────────────────┬────────────┐   ┌─────────────────────┬──────────────...
│ Thread 0                    │ Values       │   │ Thread 1                 │ Values     │   │ Thread 2            │ Values       ...
├─────────────────────────────┼──────────────┤   ├──────────────────────────┼────────────┤   ├─────────────────────┼──────────────...
│ zero                        │ 285164287    │   │ zero                     │ 3880950223 │   │ zero                │ 2897188730   ...
│ dbg_reserved                │ 3414040523   │   │ dbg_reserved             │ 4044108104 │   │ dbg_reserved        │ 2164203974   ...
│ dbg_msg                     │ 4753929      │   │ dbg_msg                  │ 163997888  │   │ dbg_msg             │ 1158676034   ...
│ dbg_ckid                    │ 1482752176   │   │ dbg_ckid                 │ 3362107486 │   │ dbg_ckid            │ 538508278    ...
│ operand_base_addr           │ 0x7c08de32   │   │ perf_dbus_cntl           │ 2203916353 │   │ dest_offset_lo      │ 2598585506   ...
│ operand_offset_addr         │ 0xa37e0823   │   │ perf_mem_dump_cntl_clear │ 556570113  │   │ gpr_5               │ 1497579271   ...
│ gpr_6                       │ 3745942921   │   │ perf_mem_dump_cntl_set   │ 1407459502 │   │ gpr_6               │ 240942339    ...
│ gpr_7                       │ 3458294048   │   │ perf_cnt_start           │ 3125546662 │   │ gpr_7               │ 2669755383   ...
│ zero_0                      │ 1220805684   │   │ perf_cnt_stop            │ 2953036999 │   │ dest_offset_hi      │ 3080291429   ...
│ zero_1                      │ 537528324    │   │ perf_epoch_base_addr     │ 0xcb7f0bac │   │ gpr_9               │ 2851332583   ...
│ zero_2                      │ 2336598402   │   │ perf_epoch_offset        │ 2290295791 │   │ gpr_10              │ 1421275645   ...
│ zero_3                      │ 813354776    │   │ gpr_11                   │ 2454041245 │   │ gpr_11              │ 2368976958   ...
│ tmp0                        │ 1606902117   │   │ gpr_12                   │ 1783725703 │   │ output_addr         │ 0x8480121c   ...
│ tmp1                        │ 5833835      │   │ gpr_13                   │ 2735901599 │   │ gpr_13              │ 4077400479   ...
│ tile_size                   │ 4201271044   │   │ gpr_14                   │ 4067168315 │   │ gpr_14              │ 2046501369   ...
...
```
Prints general purpose registers for threads 0 and 1 for current device and core
```
tensix gpr -t 0,1
```
Output:
```
Tensix registers for location 0,0 on device 0
GPR
┌─────────────────────────────┬──────────────┐   ┌──────────────────────────┬────────────┐
│ Thread 0                    │ Values       │   │ Thread 1                 │ Values     │
├─────────────────────────────┼──────────────┤   ├──────────────────────────┼────────────┤
│ zero                        │ 285164287    │   │ zero                     │ 3880950223 │
│ dbg_reserved                │ 3414040523   │   │ dbg_reserved             │ 4044108104 │
│ dbg_msg                     │ 4753929      │   │ dbg_msg                  │ 163997888  │
│ dbg_ckid                    │ 1482752176   │   │ dbg_ckid                 │ 3362107486 │
│ operand_base_addr           │ 0x7c08de32   │   │ perf_dbus_cntl           │ 2203916353 │
│ operand_offset_addr         │ 0xa37e0823   │   │ perf_mem_dump_cntl_clear │ 556570113  │
│ gpr_6                       │ 3745942921   │   │ perf_mem_dump_cntl_set   │ 1407459502 │
│ gpr_7                       │ 3458294048   │   │ perf_cnt_start           │ 3125546662 │
│ zero_0                      │ 1220805684   │   │ perf_cnt_stop            │ 2953036999 │
│ zero_1                      │ 537528324    │   │ perf_epoch_base_addr     │ 0xcb7f0bac │
│ zero_2                      │ 2336598402   │   │ perf_epoch_offset        │ 2290295791 │
│ zero_3                      │ 813354776    │   │ gpr_11                   │ 2454041245 │
│ tmp0                        │ 1606902117   │   │ gpr_12                   │ 1783725703 │
│ tmp1                        │ 5833835      │   │ gpr_13                   │ 2735901599 │
│ tile_size                   │ 4201271044   │   │ gpr_14                   │ 4067168315 │
...
```
Prints RWC group for current device and core
```
tensix rwc
```
Output:
```
Tensix registers for location 0,0 on device 0
RWCs
┌─────────────────┬──────────┐   ┌─────────────────┬──────────┐   ┌─────────────────────┬──────────┐
│ COORDINATES_A   │ Values   │   │ COORDINATES_B   │ Values   │   │ FIDELITY_PHASE      │ Values   │
├─────────────────┼──────────┤   ├─────────────────┼──────────┤   ├─────────────────────┼──────────┤
│ rwc0_dst_cr     │ 0xf      │   │ rwc2_dst_cr     │ 0xf      │   │ rwc2_fidelity_phase │ 0x0      │
│ rwc0_dst        │ 0xf      │   │ rwc2_dst        │ 0xf      │   │ rwc1_fidelity_phase │ 0x2      │
│ rwc2_srcb_cr    │ 0xf      │   │ rwc1_dst_cr     │ 0xf      │   │ rwc0_fidelity_phase │ 0x0      │
│ rwc2_srcb       │ 0xf      │   │ rwc1_dst        │ 0xf      │   └─────────────────────┴──────────┘
│ rwc1_srcb_cr    │ 0xf      │   └─────────────────┴──────────┘
│ rwc1_srcb       │ 0xf      │
│ rwc0_srcb_cr    │ 0xf      │
│ rwc0_srcb       │ 0xf      │
│ rwc2_srca_cr    │ 0xf      │
│ rwc2_srca       │ 0xf      │
│ rwc1_srca_cr    │ 0xf      │
│ rwc1_srca       │ 0xf      │
│ rwc0_srca_cr    │ 0xf      │
│ rwc0_srca       │ 0xf      │
└─────────────────┴──────────┘
```
Prints RWC group for current device and core using L1 address 0x0
```
tensix rwc -a 0x0
```
Output:
```
Tensix registers for location 0,0 on device 0
RWCs
┌─────────────────┬──────────┐   ┌─────────────────┬──────────┐   ┌─────────────────────┬──────────┐
│ COORDINATES_A   │ Values   │   │ COORDINATES_B   │ Values   │   │ FIDELITY_PHASE      │ Values   │
├─────────────────┼──────────┤   ├─────────────────┼──────────┤   ├─────────────────────┼──────────┤
│ rwc0_dst_cr     │ 0xf      │   │ rwc2_dst_cr     │ 0xf      │   │ rwc2_fidelity_phase │ 0x0      │
│ rwc0_dst        │ 0xf      │   │ rwc2_dst        │ 0xf      │   │ rwc1_fidelity_phase │ 0x2      │
│ rwc2_srcb_cr    │ 0xf      │   │ rwc1_dst_cr     │ 0xf      │   │ rwc0_fidelity_phase │ 0x0      │
│ rwc2_srcb       │ 0xf      │   │ rwc1_dst        │ 0xf      │   └─────────────────────┴──────────┘
│ rwc1_srcb_cr    │ 0xf      │   └─────────────────┴──────────┘
│ rwc1_srcb       │ 0xf      │
│ rwc0_srcb_cr    │ 0xf      │
│ rwc0_srcb       │ 0xf      │
│ rwc2_srca_cr    │ 0xf      │
│ rwc2_srca       │ 0xf      │
│ rwc1_srca_cr    │ 0xf      │
│ rwc1_srca       │ 0xf      │
│ rwc0_srca_cr    │ 0xf      │
│ rwc0_srca       │ 0xf      │
└─────────────────┴──────────┘
```
Prints ADC group for current device and core
```
tensix adc
```
Output:
```
Tensix registers for location 0,0 on device 0
ADCs
No L1 address provided. Disabling atomic group reading for ADC group. Use -a option to specify L1 address.
┌────────────────────────────┬──────────┐   ┌──────────────────────────┬──────────┐   ┌──────────────────────────┬──────────┐
│ ADCS0_UNPACKER0_CHANNEL0   │ Values   │   │ ADCS2_PACKERS_CHANNEL1   │ Values   │   │ ADCS2_PACKERS_CHANNEL0   │ Values   │
├────────────────────────────┼──────────┤   ├──────────────────────────┼──────────┤   ├──────────────────────────┼──────────┤
│ w_cr                       │ 0x0      │   │ w_cr                     │ 0x0      │   │ w_cr                     │ 0x0      │
│ w_counter                  │ 0x0      │   │ w_counter                │ 0x0      │   │ w_counter                │ 0x0      │
│ z_cr                       │ 0x0      │   │ z_cr                     │ 0x0      │   │ z_cr                     │ 0x0      │
│ z_counter                  │ 0x0      │   │ z_counter                │ 0x0      │   │ z_counter                │ 0x0      │
│ y_cr                       │ 0x0      │   │ y_cr                     │ 0x0      │   │ y_cr                     │ 0x0      │
│ y_counter                  │ 0x0      │   │ y_counter                │ 0x0      │   │ y_counter                │ 0x0      │
│ x_cr                       │ 0x0      │   │ x_cr                     │ 0x0      │   │ x_cr                     │ 0x0      │
│ x_counter                  │ 0x0      │   │ x_counter                │ 0x0      │   │ x_counter                │ 0x0      │
└────────────────────────────┴──────────┘   └──────────────────────────┴──────────┘   └──────────────────────────┴──────────┘
┌────────────────────────────┬──────────┐   ┌────────────────────────────┬──────────┐   ┌────────────────────────────┬──────────┐
│ ADCS0_UNPACKER1_CHANNEL1   │ Values   │   │ ADCS0_UNPACKER1_CHANNEL0   │ Values   │   │ ADCS0_UNPACKER0_CHANNEL1   │ Values   │
├────────────────────────────┼──────────┤   ├────────────────────────────┼──────────┤   ├────────────────────────────┼──────────┤
│ w_cr                       │ 0x0      │   │ w_cr                       │ 0x0      │   │ w_cr                       │ 0x0      │
│ w_counter                  │ 0x0      │   │ w_counter                  │ 0x0      │   │ w_counter                  │ 0x0      │
...
```
Prints ADC group for current device and core using L1 address 0x0
```
tensix adc -a 0x0
```
Output:
```
Tensix registers for location 0,0 on device 0
ADCs
┌────────────────────────────┬──────────┐   ┌──────────────────────────┬──────────┐   ┌──────────────────────────┬──────────┐
│ ADCS0_UNPACKER0_CHANNEL0   │ Values   │   │ ADCS2_PACKERS_CHANNEL1   │ Values   │   │ ADCS2_PACKERS_CHANNEL0   │ Values   │
├────────────────────────────┼──────────┤   ├──────────────────────────┼──────────┤   ├──────────────────────────┼──────────┤
│ w_cr                       │ 0x0      │   │ w_cr                     │ 0x0      │   │ w_cr                     │ 0x0      │
│ w_counter                  │ 0x0      │   │ w_counter                │ 0x0      │   │ w_counter                │ 0x0      │
│ z_cr                       │ 0x0      │   │ z_cr                     │ 0x0      │   │ z_cr                     │ 0x0      │
│ z_counter                  │ 0x0      │   │ z_counter                │ 0x0      │   │ z_counter                │ 0x0      │
│ y_cr                       │ 0x0      │   │ y_cr                     │ 0x0      │   │ y_cr                     │ 0x0      │
│ y_counter                  │ 0x0      │   │ y_counter                │ 0x0      │   │ y_counter                │ 0x0      │
│ x_cr                       │ 0x0      │   │ x_cr                     │ 0x0      │   │ x_cr                     │ 0x0      │
│ x_counter                  │ 0x0      │   │ x_counter                │ 0x0      │   │ x_counter                │ 0x0      │
└────────────────────────────┴──────────┘   └──────────────────────────┴──────────┘   └──────────────────────────┴──────────┘
┌────────────────────────────┬──────────┐   ┌────────────────────────────┬──────────┐   ┌────────────────────────────┬──────────┐
│ ADCS0_UNPACKER1_CHANNEL1   │ Values   │   │ ADCS0_UNPACKER1_CHANNEL0   │ Values   │   │ ADCS0_UNPACKER0_CHANNEL1   │ Values   │
├────────────────────────────┼──────────┤   ├────────────────────────────┼──────────┤   ├────────────────────────────┼──────────┤
│ w_cr                       │ 0x0      │   │ w_cr                       │ 0x0      │   │ w_cr                       │ 0x0      │
│ w_counter                  │ 0x0      │   │ w_counter                  │ 0x0      │   │ w_counter                  │ 0x0      │
│ z_cr                       │ 0x0      │   │ z_cr                       │ 0x0      │   │ z_cr                       │ 0x0      │
...
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--verbose, -v`: Execute command with verbose output. [default: False]
- `--neo, --neo` = **\<neo-id\>**: NEO to address inside the block at the location: a NEO id, or None. Defaults to the current NEO.






## dump-coverage / cov

### Usage

```
dump-coverage <elf> <gcda_path> [<gcno_copy_path>] [-d <device>...] [-l <loc>]
```


### Description

Get coverage data for a given ELF. Extract the gcda from the given core
and place it into the output directory along with its gcno.


### Arguments

- `elf`: Path to the currently running ELF
- `gcda_path`: Output path for the gcda
- `gcno_copy_path`: Optional path to copy the gcno file


### Examples

Pre-requisite: we have to run the elf before running coverage
```
re build/riscv-src/wormhole/cov_test.coverage.brisc.elf -r brisc
```
Command:
```
cov build/riscv-src/wormhole/cov_test.coverage.brisc.elf cov_test.gcda cov_test.gcno
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.






## dump-device / dump

### Usage

```
dump-device <file> [-d <device>...]
```


### Description

Captures the L1, registers and core state of every tile of a device, and the debug bus of its Tensix tiles,
into an SQLite file. It stops every core of the Tensix, Ethernet and DRAM tiles and overwrites part of L1, so
reset the device afterwards. The dump is best effort: what cannot be read is listed with the reason, and the
rest is saved.


### Arguments

- `file`: Path of the SQLite file to write; it must not exist yet. With more than one device, the device ID is added before the extension.


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.






## dump-gpr / gpr

### Usage

```
gpr [ <reg-list> ] [ -d <device> ] [ -l <loc> ] [ -r <risc> ] [ --neo <neo-id> ]
```


### Description

Prints all RISC-V registers for BRISC, TRISC0, TRISC1, and TRISC2 on the current core.
If the core cannot be halted, it prints nothing. If core is not active, an exception
is thrown.


### Options

- `reg-list`: List of registers to dump, comma-separated


### Examples

Command:
```
gpr
```
Output:
```
RISC-V registers for location 0,0 on device 0
Register     brisc       trisc0    trisc1    trisc2    ncrisc
-----------  ----------  --------  --------  --------  --------
0 - zero     0x00000000
1 - ra       0x00000188
2 - sp       0xffb00ff0
3 - gp       0x0000c800
4 - tp       0x00016000
5 - t0       0x00000000
6 - t1       0x00000000
7 - t2       0x00000000
8 - s0 / fp  0x00000000
9 - s1       0x00000000
10 - a0      0xffb00fe0
11 - a1      0x00000104
12 - a2      0x00000100
13 - a3      0x00000001
14 - a4      0x00000000
15 - a5      0x00000000
16 - a6      0x00014000
...
```
Command:
```
gpr ra,sp,pc
```
Output:
```
RISC-V registers for location 0,0 on device 0
Register    brisc       trisc0    trisc1    trisc2    ncrisc
----------  ----------  --------  --------  --------  --------
1 - ra      0x00000188
2 - sp      0xffb00ff0
32 - pc     0x00000188
Soft reset  False       True      True      True      True
Halted      False       -         -         -         -
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--risc, -r` = **\<risc-name\>**: RiscV name (e.g. brisc, triscs0, trisc1, trisc2, ncrisc, erisc). [default: all]
- `--neo, --neo` = **\<neo-id\>**: NEO to address inside the block at the location: a NEO id, or None. Defaults to the current NEO.






## gdb

### Usage

```
gdb start [<port>]
gdb stop
```


### Description

Starts or stops gdb server.


### Options

- `port`: Port of the GDB server. If not specified, an available port will be chosen.


### Examples

Command:
```
gdb start
```
Command:
```
gdb start 6767
```
Command:
```
gdb stop
```






## go

### Usage

```
go [-n <noc>] [ -d <device> ] [ -l <noc-loc> ] [ --neo <neo-id> ]
go <noc-loc> [-n <noc>] [ -d <device> ] [ --neo <neo-id> ]
```


### Description

Sets the current device/location/noc/neo.
Arguments:
noc-loc     Optional. X-Y or R,C, or dram channel (e.g. ch3). Use interchangeably with -l <loc>.


### Options

- `-n` = **\<noc\>**: NOC to use for communication with the device. Accepts a number or name (case-insensitive): 0/NOC0, 1/NOC1, 2/SYSTEM_NOC.


### Examples

Command:
```
go -n 1 -d 0 -l 0,0 --neo 0
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--neo, --neo` = **\<neo-id\>**: NEO to address inside the block at the location: a NEO id, or None. Defaults to the current NEO.






## help / h

### Usage

```
help [--all] [-v] [<command>]
```


### Description

Prints documentation summary. Use -v for details. If a command name is specified, it prints documentation for that command only.


### Options

- `-v`: If specified, prints verbose documentation.
- `--all`: If specified, prints all commands.


### Examples

Command:
```
help exit
```
Output:
```
Full Name      Short    Description
-------------  -------  -----------------------------------------------------------------------------------
exit           x
                        Description:
                          Exits the program. The optional argument represents the exit code. Defaults to 0.
-------------  -------  -----------------------------------------------------------------------------------
```
Command:
```
help -v exit
```
Output:
```
Full Name      Short    Description
-------------  -------  -----------------------------------------------------------------------------------
exit           x
                        Description:
                          Exits the program. The optional argument represents the exit code. Defaults to 0.
-------------  -------  -----------------------------------------------------------------------------------
```
Command:
```
help --all
```
Output:
```
Full Name           Short    Description
------------------  -------  -----------------------------------------------------------------------------------------------------...
exit                x        Exits the program. The optional argument represents the exit code. Defaults to 0.
reload              rl       Reloads files in cli_commands directory. Useful for development of commands.
help                h        Prints documentation summary. Use -v for details. If a command name is specified, it prints documenta...
burst-read-xy       brxy     Reads a block of data at <addr> on <noc-loc>, or at the current location when <noc-loc> is omitted.
callstack           bt       Prints callstack using provided elf for a given RiscV core.
debug-bus           dbus     Commands for RISC-V debugging:
dump-overlay-state  overlay  Dumps Quasar overlay state at the given location and device, grouped by logical block. (not supported...
dump-tensix-state   tensix   Prints the tensix state group of the given name, at the specified location and device.
dump-gpr            gpr      Prints all RISC-V registers for BRISC, TRISC0, TRISC1, and TRISC2 on the current core.
perf-counters       pcnt     Read and control Tensix hardware performance counters on a functional worker core.
read                r        Reads and prints a block of data from address 'address'.
riscv               rv       Commands for RISC-V debugging:
search-memory       search   Searches for a byte pattern in device memory. Pattern elements are encoded as
tensix-reg          reg      Prints/writes to the specified register, at the specified location and device.
write               w        Writes a block of data to address 'address'.
write-xy            wxy      Writes a data word to address <addr> at <noc-loc>, or at the current location when <noc-loc> is omitt...
device              d        Shows a device summary. When no argument is supplied, shows the status of the RISC-V for all devices.
dump-coverage       cov      Get coverage data for a given ELF. Extract the gcda from the given core
...
```






## noc / nc

### Usage

```
noc [-d <device>] [--noc <noc-id>] [-l <loc>] [-s]
noc status [-d <device>] [--noc <noc-id>] [-l <loc>] [-s]
noc all [-d <device>] [-l <loc>] [-s]
noc register (<reg-names> | --search <reg-pattern> [--max <max-regs>]) [-d <device>] [--noc <noc-id>] [-l <loc>] [-s]
```


### Description

Displays NOC (Network on Chip) registers.
• "noc" is a shortcut for "noc status".
• "noc status" prints status registers for transaction counters.
• "noc all" prints all registers.
• "noc register <reg-names>" prints specific register(s) by name.
• "noc register --search <reg-pattern>" searches through all registers with the given wildcard pattern.


### Arguments

- `noc-id`: Identifier for the NOC, a number or name (case-insensitive): 0/NOC0, 1/NOC1 [default: both noc0 and noc1]
- `reg-names`: Name of specific NOC register(s) to display, can be comma-separated
- `reg-pattern`: Pattern in wildcard format for finding registers (mutually exclusive with <reg-names>)
- `max-regs`: Limit --search output (default: 10, use --max "all" to print all matches)


### Options

- `-s,` = **--simple**: Print simple output


### Examples

Prints status registers for device 0 on 0,0
```
noc status -d 0 -l 0,0
```
Output:
```
==== Device 0 - Location: 1-2
NOC0 Status Registers
              Transaction Counters (Sent)                              Transaction Counters (Received)
╭────────────────────────────┬────────────┬────────────╮ ╭────────────────────────────────┬────────────┬────────────╮
│ Name                       │ Address    │ Value      │ │ Name                           │ Address    │ Value      │
├────────────────────────────┼────────────┼────────────┤ ├────────────────────────────────┼────────────┼────────────┤
│ write acks received        │ 0xffb20204 │ 0x00000000 │ │ write acks sent                │ 0xffb202c4 │ 0x0000001b │
│ read resps received        │ 0xffb20208 │ 0x00000000 │ │ read resps sent                │ 0xffb202c8 │ 0x00000007 │
│ read words received        │ 0xffb2020c │ 0x00000000 │ │ read words sent                │ 0xffb202cc │ 0x00000007 │
│ read reqs sent             │ 0xffb20214 │ 0x00000000 │ │ read reqs received             │ 0xffb202d4 │ 0x00000007 │
│ nonposted write words sent │ 0xffb20220 │ 0x00000000 │ │ nonposted write words received │ 0xffb202e0 │ 0x0000001b │
│ posted write words sent    │ 0xffb20224 │ 0x00000000 │ │ posted write words received    │ 0xffb202e4 │ 0x00000000 │
│ nonposted write reqs sent  │ 0xffb20228 │ 0x00000000 │ │ nonposted write reqs received  │ 0xffb202e8 │ 0x0000001b │
│ posted write reqs sent     │ 0xffb2022c │ 0x00000000 │ │ posted write reqs received     │ 0xffb202ec │ 0x00000000 │
╰────────────────────────────┴────────────┴────────────╯ ╰────────────────────────────────┴────────────┴────────────╯

NOC1 Status Registers
              Transaction Counters (Sent)                              Transaction Counters (Received)
╭────────────────────────────┬────────────┬────────────╮ ╭────────────────────────────────┬────────────┬────────────╮
│ Name                       │ Address    │ Value      │ │ Name                           │ Address    │ Value      │
...
```
Prints status registers with simple output
```
noc status -s
```
Output:
```
==== Device 0 - Location: 1-2
NOC0 Status Registers
              Transaction Counters (Sent)

  write acks received          0xffb20204   0x00000000
  read resps received          0xffb20208   0x00000000
  read words received          0xffb2020c   0x00000000
  read reqs sent               0xffb20214   0x00000000
  nonposted write words sent   0xffb20220   0x00000000
  posted write words sent      0xffb20224   0x00000000
  nonposted write reqs sent    0xffb20228   0x00000000
  posted write reqs sent       0xffb2022c   0x00000000


              Transaction Counters (Received)

  write acks sent                  0xffb202c4   0x0000001b
  read resps sent                  0xffb202c8   0x00000007
  read words sent                  0xffb202cc   0x00000007
  read reqs received               0xffb202d4   0x00000007
...
```
Prints a specific register value
```
noc register NIU_MST_RD_REQ_SENT
```
Output:
```
==== Device 0 - Location: 1-2
                 NOC0 Registers
╭─────────────────────┬────────────┬────────────╮
│ Name                │ Address    │ Value      │
├─────────────────────┼────────────┼────────────┤
│ NIU_MST_RD_REQ_SENT │ 0xffb20214 │ 0x00000000 │
╰─────────────────────┴────────────┴────────────╯

                 NOC1 Registers
╭─────────────────────┬────────────┬────────────╮
│ Name                │ Address    │ Value      │
├─────────────────────┼────────────┼────────────┤
│ NIU_MST_RD_REQ_SENT │ 0xffb30214 │ 0x00000000 │
╰─────────────────────┴────────────┴────────────╯

```
Prints multiple registers
```
noc register NIU_MST_RD_REQ_SENT,NIU_MST_RD_DATA_WORD_RECEIVED
```
Output:
```
==== Device 0 - Location: 1-2
                      NOC0 Registers
╭───────────────────────────────┬────────────┬────────────╮
│ Name                          │ Address    │ Value      │
├───────────────────────────────┼────────────┼────────────┤
│ NIU_MST_RD_DATA_WORD_RECEIVED │ 0xffb2020c │ 0x00000000 │
│ NIU_MST_RD_REQ_SENT           │ 0xffb20214 │ 0x00000000 │
╰───────────────────────────────┴────────────┴────────────╯

                      NOC1 Registers
╭───────────────────────────────┬────────────┬────────────╮
│ Name                          │ Address    │ Value      │
├───────────────────────────────┼────────────┼────────────┤
│ NIU_MST_RD_DATA_WORD_RECEIVED │ 0xffb3020c │ 0x00000000 │
│ NIU_MST_RD_REQ_SENT           │ 0xffb30214 │ 0x00000000 │
╰───────────────────────────────┴────────────┴────────────╯

```
Show all registers that have "_RD" in their name
```
noc register --search *_RD* --max all
```
Output:
```
==== Device 0 - Location: 1-2
                      NOC0 Registers
╭───────────────────────────────┬────────────┬────────────╮
│ Name                          │ Address    │ Value      │
├───────────────────────────────┼────────────┼────────────┤
│ NIU_MST_RD_RESP_RECEIVED      │ 0xffb20208 │ 0x00000000 │
│ NIU_MST_RD_DATA_WORD_RECEIVED │ 0xffb2020c │ 0x00000000 │
│ NIU_MST_RD_REQ_SENT           │ 0xffb20214 │ 0x00000000 │
│ NIU_MST_RD_REQ_STARTED        │ 0xffb20238 │ 0x00000000 │
│ NIU_SLV_RD_RESP_SENT          │ 0xffb202c8 │ 0x00000007 │
│ NIU_SLV_RD_DATA_WORD_SENT     │ 0xffb202cc │ 0x00000007 │
│ NIU_SLV_RD_REQ_RECEIVED       │ 0xffb202d4 │ 0x00000007 │
╰───────────────────────────────┴────────────┴────────────╯

                      NOC1 Registers
╭───────────────────────────────┬────────────┬────────────╮
│ Name                          │ Address    │ Value      │
├───────────────────────────────┼────────────┼────────────┤
│ NIU_MST_RD_RESP_RECEIVED      │ 0xffb30208 │ 0x00000000 │
│ NIU_MST_RD_DATA_WORD_RECEIVED │ 0xffb3020c │ 0x00000000 │
...
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.






## perf-counters / pcnt

### Usage

```
perf-counters list [-d <device>] [-l <loc>] [--neo <neo-id>]
perf-counters reset [--block=<name>] [-d <device>] [-l <loc>] [--neo <neo-id>]
perf-counters start [--block=<name>] [-d <device>] [-l <loc>] [--neo <neo-id>]
perf-counters stop [--block=<name>] [-d <device>] [-l <loc>] [--neo <neo-id>]
perf-counters read [--snapshot] [--block=<name>] [--counter=<id>] [--active] [-d <device>] [-l <loc>] [--neo <neo-id>]
```


### Description

Read and control Tensix hardware performance counters on a functional worker core.


### Options

- `--block` = **\<name\>**: Block to operate on (FPU, INSTRN_THREAD, TDMA_UNPACK, TDMA_PACK). [Default: all]
- `--counter` = **\<id\>**: Counter id (0..511) or human name from the block's counter map. For read: omit to read every counter in the selected block(s).
- `--snapshot`: Take two snapshots over a 100ms interval and report the delta between them. Without --snapshot, ``read`` does a single read and omits the Δ column.
- `--active`: Only show counters whose value changed during the snapshot window. Requires --snapshot.


### Examples

Command:
```
perf-counters list
```
Output:
```

=== Perf Counter Blocks: chip=0 core=1-2 (0,0) ===

            FPU                         INSTRN_THREAD                     TDMA_UNPACK                      TDMA_PACK
╭─────┬────────────────────╮ ╭─────┬───────────────────────────╮ ╭─────┬─────────────────────╮ ╭─────┬──────────────────────────╮
│ ID  │ Counter            │ │ ID  │ Counter                   │ │ ID  │ Counter             │ │ ID  │ Counter                  │
├─────┼────────────────────┤ ├─────┼───────────────────────────┤ ├─────┼─────────────────────┤ ├─────┼──────────────────────────┤
│ 0   │ fpu_op_valid       │ │ 0   │ cfg_instrn[0]             │ │ 0   │ unpack_busy[3]      │ │ 0   │ packer_dest_read_avail   │
│ 1   │ sfpu_op_valid      │ │ 1   │ cfg_instrn[1]             │ │ 1   │ unpack_busy[2]      │ │ 7   │ packer_busy              │
│ 257 │ fpu_or_sfpu_instrn │ │ 2   │ cfg_instrn[2]             │ │ 2   │ unpack_busy[1]      │ │ 260 │ math_no_dest_wr_stall    │
╰─────┴────────────────────╯ │ 4   │ sync_instrn[0]            │ │ 3   │ unpack_busy[0]      │ │ 261 │ math_no_scoreboard_stall │
                             │ 5   │ sync_instrn[1]            │ │ 4   │ srca_write_req      │ ╰─────┴──────────────────────────╯
                             │ 6   │ sync_instrn[2]            │ │ 5   │ srcb_write_req      │
                             │ 8   │ thcon_instrn[0]           │ │ 6   │ math_instrn_avail   │
                             │ 9   │ thcon_instrn[1]           │ │ 7   │ math_instrn_started │
                             │ 10  │ thcon_instrn[2]           │ │ 9   │ math_no_post_stall  │
                             │ 12  │ xsrch_instrn[0]           │ │ 10  │ math_no_data_hazard │
                             │ 13  │ xsrch_instrn[1]           │ │ 261 │ srca_write          │
                             │ 14  │ xsrch_instrn[2]           │ │ 263 │ srcb_write          │
                             │ 16  │ instissue_instrn[0]       │ ╰─────┴─────────────────────╯
...
```
Command:
```
perf-counters reset -l 0,0
```
Output:
```
chip=0  core=1-2 (0,0): reset all blocks
```
Command:
```
perf-counters start
```
Output:
```
chip=0  core=1-2 (0,0): start all blocks
```
Command:
```
perf-counters read
```
Output:
```

=== Perf Counter Read: chip=0 core=1-2 (0,0) ===

                           FPU                                                           INSTRN_THREAD                            ...
╭─────┬────────────────────┬────────────────┬───────────╮       ╭─────┬───────────────────────────┬────────────────┬───────────╮ ╭...
│ ID  │ Counter            │ Value          │ ref_cnt   │       │ ID  │ Counter                   │ Value          │ ref_cnt   │ │...
├─────┼────────────────────┼────────────────┼───────────┤       ├─────┼───────────────────────────┼────────────────┼───────────┤ ├...
│ 0   │ fpu_op_valid       │ 0 (0x00000000) │ 187793362 │       │ 0   │ cfg_instrn[0]             │ 0 (0x00000000) │ 187867153 │ │...
│ 1   │ sfpu_op_valid      │ 0 (0x00000000) │ 187822573 │       │ 1   │ cfg_instrn[1]             │ 0 (0x00000000) │ 187893967 │ │...
│ 257 │ fpu_or_sfpu_instrn │ 0 (0x00000000) │ 187851137 │       │ 2   │ cfg_instrn[2]             │ 0 (0x00000000) │ 187920651 │ │...
╰─────┴────────────────────┴────────────────┴───────────╯       │ 4   │ sync_instrn[0]            │ 0 (0x00000000) │ 187947619 │ │...
                                                                │ 5   │ sync_instrn[1]            │ 0 (0x00000000) │ 187974533 │ │...
                                                                │ 6   │ sync_instrn[2]            │ 0 (0x00000000) │ 188001204 │ │...
                                                                │ 8   │ thcon_instrn[0]           │ 0 (0x00000000) │ 188027153 │ │...
                                                                │ 9   │ thcon_instrn[1]           │ 0 (0x00000000) │ 188052902 │ │...
                                                                │ 10  │ thcon_instrn[2]           │ 0 (0x00000000) │ 188079532 │ │...
                                                                │ 12  │ xsrch_instrn[0]           │ 0 (0x00000000) │ 188105588 │ │...
                                                                │ 13  │ xsrch_instrn[1]           │ 0 (0x00000000) │ 188131682 │ │...
                                                                │ 14  │ xsrch_instrn[2]           │ 0 (0x00000000) │ 188157670 │ │...
                                                                │ 16  │ instissue_instrn[0]       │ 0 (0x00000000) │ 188184147 │ ╰...
...
```
Command:
```
perf-counters read --snapshot --active
```
Output:
```

=== Perf Counter Read: chip=0 core=1-2 (0,0) ===

  (no counters changed)
```
Command:
```
perf-counters read --block=FPU
```
Output:
```

=== Perf Counter Read: chip=0 core=1-2 (0,0) ===

                           FPU
╭─────┬────────────────────┬────────────────┬───────────╮
│ ID  │ Counter            │ Value          │ ref_cnt   │
├─────┼────────────────────┼────────────────┼───────────┤
│ 0   │ fpu_op_valid       │ 0 (0x00000000) │ 642955985 │
│ 1   │ sfpu_op_valid      │ 0 (0x00000000) │ 642987168 │
│ 257 │ fpu_or_sfpu_instrn │ 0 (0x00000000) │ 643015928 │
╰─────┴────────────────────┴────────────────┴───────────╯

```
Command:
```
perf-counters read --block=FPU --counter=fpu_or_sfpu_instrn
```
Output:
```
0
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--neo, --neo` = **\<neo-id\>**: NEO to address inside the block at the location: a NEO id, or None. Defaults to the current NEO.






## r

### Usage

```
read <address> [ <word-count> ] [ --format=hex8 ] [ --unsafe ] [ --register-access | --no-register-access ] [ -r <risc_name> ] [ -d <device> ] [ -l <loc> ] [ --neo <neo-id> ]
```


### Description

Reads and prints a block of data from address 'address'.


### Arguments

- `address`: Address to read from
- `word-count`: Number of words to read. [Default: 1]


### Options

- `--format` = **\<F\>**: Data format. Options: i8, i16, i32, hex8, hex16, hex32 [default: hex8]
- `-r` = **\<risc_name\>**: RISC core name if you want to read memory that is not exposed on NOC.
- `--unsafe`: Experts mode, allow reading everything (bypass safety checks).
- `--register-access`: Read over NOC as registers, 4 bytes at a time and without DMA.
- `--no-register-access`: Read over NOC in bulk, even outside of L1 and DRAM. If neither is given, access type is decided based on memory map.


### Examples

Read 1 word from address 0
```
read 0x0 1
```
Output:
```
Device 0 [0x261832091] | Location 1-2 (0,0) | Block l1 : 0x00000000 (1 bytes)
0x00000000:  93
```
Read 16 words from address 0
```
read 0x0 16
```
Output:
```
Device 0 [0x261832091] | Location 1-2 (0,0) | Block l1 : 0x00000000 (16 bytes)
0x00000000:  93  02  00  00  13  03  00  00  63  80  62  0a  b7  12  b1  ff
```
Prints 32 bytes in i8 format
```
read 0x0 32 --format i8
```
Output:
```
Device 0 [0x261832091] | Location 1-2 (0,0) | Block l1 : 0x00000000 (32 bytes)
0x00000000:  147  2  0  0  19  3   0   0  99  128  98  10  183  18  177  255
0x00000010:  19   3  0  0  19  83  67  0  35  160  98  0   183  18  177  255
```
Read 16 words from brisc private data memory
```
read 0xFFB0000 -r brisc 16
```
Read trisc0 private memory of NEO 1 (Quasar)
```
read 0x0 4 -r trisc0 --neo 1
```
Read 16 words from address 0, 4 bytes at a time
```
read 0x0 16 --register-access
```
Output:
```
Device 0 [0x261832091] | Location 1-2 (0,0) | Block l1 : 0x00000000 (16 bytes)
0x00000000:  93  02  00  00  13  03  00  00  63  80  62  0a  b7  12  b1  ff
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--neo, --neo` = **\<neo-id\>**: NEO to address inside the block at the location: a NEO id, or None. Defaults to the current NEO.






## rv

### Usage

```
riscv (halt | step | cont | status) [-d <device>] [-r <risc>] [-l <loc>] [--neo <neo-id>]
riscv rd [<address>] [-d <device>] [-r <risc>] [-l <loc>] [--neo <neo-id>]
riscv rreg [<index>] [-d <device>] [-r <risc>] [-l <loc>] [--neo <neo-id>]
riscv wr [<address>] [<data>] [-d <device>] [-r <risc>] [-l <loc>] [--neo <neo-id>]
riscv wreg [<index>] [<data>] [-d <device>] [-r <risc>] [-l <loc>] [--neo <neo-id>]
riscv bkpt (set | del) [<address>] [-d <device>] [-r <risc>] [-l <loc>] [--neo <neo-id>] [-pt <point>]
riscv wchpt (setr | setw | setrw | del) [<address>] [<data>] [-d <device>] [-r <risc>] [-l <loc>] [--neo <neo-id>] [-pt <point>]
riscv reset [1 | 0] [-d <device>] [-r <risc>] [-l <loc>] [--neo <neo-id>]
```


### Description

Commands for RISC-V debugging:
- halt:    Stop the core and enter debug mode.
- step:    Execute one instruction and reenter debug mode.
- cont:    Exit debug mode and continue execution.
- status:  Print the status of the core.
- rd:      Read a word from memory.
- wr:      Write a word to memory.
- rreg:    Read a word from register.
- wreg:    Write a word to register.
- bkpt:    Set or delete a breakpoint. Address is required for setting.
- wchpt:   Set or delete a watchpoint. Address is required for setting.
- reset:   Sets (1) or clears (0) the reset signal for the core. If no argument is provided: set and clear.


### Options

- `-pt` = **\<point\>**: Index of the breakpoint or watchpoint register. 8 points are supported (0-7).


### Examples

Halt brisc
```
riscv halt
```
Halt trisc0 of NEO
```
riscv halt --neo 1 -r trisc0
```
Print status
```
riscv status
```
Output:
```
  HALTED PC=0x00000188 - brisc 0,0 [0]
  IN RESET - trisc0 0,0 [0]
  IN RESET - trisc1 0,0 [0]
  IN RESET - trisc2 0,0 [0]
```
Step
```
riscv step
```
Continue
```
riscv cont
```
Write a word to address 0
```
riscv wr 0x0 0x2010006f
```
Read a word from address 0
```
riscv rd 0x0
```
Write a word to register 1
```
riscv wreg 1 0xabcd
```
Read a word from register 1
```
riscv rreg 1
```
Set breakpoint
```
riscv bkpt set 0 0x1244
```
Output:
```
Setting breakpoint at address 0 for brisc 0,0 [0]
Setting breakpoint at address 0 for trisc0 0,0 [0]
Setting breakpoint at address 0 for trisc1 0,0 [0]
Setting breakpoint at address 0 for trisc2 0,0 [0]
```
Delete breakpoint
```
riscv bkpt del 0
```
Output:
```
Deleting breakpoint 0 for brisc 0,0 [0]
Deleting breakpoint 0 for trisc0 0,0 [0]
Deleting breakpoint 0 for trisc1 0,0 [0]
Deleting breakpoint 0 for trisc2 0,0 [0]
```
Set a read watchpoint
```
riscv wchpt setr 0 0xc
```
Output:
```
Setting read watchpoint at address 0 for brisc 0,0 [0]
Setting read watchpoint at address 0 for trisc0 0,0 [0]
Setting read watchpoint at address 0 for trisc1 0,0 [0]
Setting read watchpoint at address 0 for trisc2 0,0 [0]
```
Set a write watchpoint
```
riscv wchpt setw 0 0xc
```
Output:
```
Setting write watchpoint at address 0 for brisc 0,0 [0]
Setting write watchpoint at address 0 for trisc0 0,0 [0]
Setting write watchpoint at address 0 for trisc1 0,0 [0]
Setting write watchpoint at address 0 for trisc2 0,0 [0]
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--risc, -r` = **\<risc-name\>**: RiscV name (e.g. brisc, triscs0, trisc1, trisc2, ncrisc, erisc). [default: all]
- `--neo, --neo` = **\<neo-id\>**: NEO to address inside the block at the location: a NEO id, or None. Defaults to the current NEO.






## run-elf / re

### Usage

```
run-elf <elf-file> [ -v ] [ -d <device> ] [ -r <risc> ] [ -l <loc> ] [ --neo <neo-id> ]
```


### Description

Loads an elf file into a brisc and runs it.


### Options

- `-r` = **\<risc\>**: RiscV name (brisc, triscs0, triscs1, triscs2, ncrisc, erisc). [default: first risc]


### Examples

Command:
```
run-elf build/riscv-src/wormhole/sample.debug.brisc.elf
```
Command:
```
run-elf build/riscv-src/wormhole/sample.debug.brisc.elf -r trisc0 --neo 1
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--verbose, -v`: Execute command with verbose output. [default: False]
- `--neo, --neo` = **\<neo-id\>**: NEO to address inside the block at the location: a NEO id, or None. Defaults to the current NEO.






## search

### Usage

```
search <pattern>... [--start <start>] [--end <end>] [--width <width>] [--read-size <rs>] [--max-results <n>] [--unsafe] [-r <risc_name>] [-d <device>] [-l <loc>] [--neo <neo-id>]
```


### Description

Searches for a byte pattern in device memory. Pattern elements are encoded as
little-endian integers. With --width=auto (default), the width is determined once
as the minimum power-of-2 byte count needed to represent the largest element, and
applied uniformly to all elements.


### Arguments

- `pattern`: One or more integer values forming the byte pattern to search for.


### Options

- `--start` = **\<start\>**: Start address for the search. Defaults to 0, or to the start of RISC private memory if -r is specified.
- `--end` = **\<end\>**: End address (exclusive) or 'all'. If omitted, searches only the block containing --start. 'all' searches all blocks from --start onwards.
- `--width` = **\<width\>**: Bytes per pattern element (any positive integer) or auto. [default: auto] auto = minimum power-of-2 byte count needed to represent the largest element, applied uniformly to all elements.
- `--read-size` = **\<rs\>**: Maximum bytes per device read. Defaults to 4 when -r is used (RISC debug hardware), or 1MB otherwise.
- `--max-results` = **\<n\>**: Maximum number of matches to return, or 'all'. [default: 1]
- `-r` = **\<risc_name\>**: RISC core name to search in private memory instead of NOC memory.
- `--unsafe`: Expert mode, allow searching everywhere (bypass safety checks).


### Examples

Search for pattern in the block containing address 0
```
search 0xDEADBEEF
```
Output:
```
Searching for pattern [0xef 0xbe 0xad 0xde] (4 byte(s))
Device 0 [0x261832091] | Location 1-2 (0,0): pattern not found.
```
Search all accessible blocks
```
search 0xDEADBEEF --end all
```
Output:
```
Searching for pattern [0xef 0xbe 0xad 0xde] (4 byte(s))
Device 0 [0x261832091] | Location 1-2 (0,0): pattern not found.
```
Search all blocks from 0x10000 onwards
```
search 0xDEADBEEF --start 0x10000 --end all
```
Output:
```
Searching for pattern [0xef 0xbe 0xad 0xde] (4 byte(s))
Device 0 [0x261832091] | Location 1-2 (0,0): pattern not found.
```
Search from address 0 to 0xFFFF
```
search 0x1234 --start 0 --end 0xFFFF
```
Output:
```
Searching for pattern [0x34 0x12] (2 byte(s))
Device 0 [0x261832091] | Location 1-2 (0,0): pattern not found.
```
Search for two 2-byte LE values (0x34 0x12 0x78 0x56)
```
search 0x1234 0x5678 --width 2
```
Output:
```
Searching for pattern [0x34 0x12 0x78 0x56] (4 byte(s))
Device 0 [0x261832091] | Location 1-2 (0,0): pattern not found.
```
Search using 64-byte reads
```
search 0xDEADBEEF --read-size 64
```
Output:
```
Searching for pattern [0xef 0xbe 0xad 0xde] (4 byte(s))
Device 0 [0x261832091] | Location 1-2 (0,0): pattern not found.
```
Search with safety checks bypassed
```
search 0xAB --unsafe
```
Output:
```
Searching for pattern [0xab] (1 byte(s))
Device 0 [0x261832091] | Location 1-2 (0,0): pattern not found.
```
Search brisc private memory (4-byte reads by default)
```
search 0xBEEF -r brisc
```
Output:
```
Searching for pattern [0xef 0xbe] (2 byte(s))
Device 0 [0x261832091] | Location 1-2 (0,0): pattern not found.
```
Search brisc private memory with 256-byte reads
```
search 0xBEEF -r brisc --read-size 256
```
Output:
```
Searching for pattern [0xef 0xbe] (2 byte(s))
Device 0 [0x261832091] | Location 1-2 (0,0): pattern not found.
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--neo, --neo` = **\<neo-id\>**: NEO to address inside the block at the location: a NEO id, or None. Defaults to the current NEO.






## server

### Usage

```
server start [--port <port>]
server stop
```


### Description

Starts or stops tt-exalens server.


### Examples

Command:
```
server start --port 5555
```
Output:
```
ttexalens-server listening on port 5555
```
Command:
```
server stop
```






## tensix-reg / reg

### Usage

```
tensix-reg <register> [--type <data-type>] [ --write <value> ] [ -d <device> ] [ -l <loc> ] [-n <noc-id> ] [ --neo <neo-id> ]
tensix-reg --search <register_pattern> [ --max <max-regs> ] [ -d <device> ] [ -l <loc> ] [-n <noc-id> ] [ --neo <neo-id> ]
```


### Description

Prints/writes to the specified register, at the specified location and device.


### Arguments

- `<register>`: Register to dump/write to. Format: <reg-type>(<reg-parameters>) or register name.
- `<reg-type>`: Register type. Options: [cfg, dbg].
- `<reg-parameters>`: Register parameters, comma separated integers. For cfg: index,mask,shift,size. For dbg: address,mask,shift,size. Mask=-1 means full mask. Defaults: mask=full mask, shift=0, size=4.
- `<register-pattern>`: Register pattern used to print register names that match it. Format: wildcard.


### Options

- `--type` = **\<data-type\>**: Data type of the register. This affects print format. Options: [INT_VALUE, ADDRESS, MASK, FLAGS, TENSIX_DATA_FORMAT]. Default: INT_VALUE.
- `--write` = **\<value\>**: Value to write to the register. If not given, register is dumped instead.
- `--max` = **\<max-regs\>**: Maximum number of register names to print when searching or all for everything. Default: 10.
- `-n` = **\<noc-id\>**: NOC ID, a number or name (case-insensitive): 0/NOC0, 1/NOC1, 2/SYSTEM_NOC. Optional. Default: 0.


### Examples

Prints configuration register with index 1, mask 0x1E000000, shift 25, size 4
```
reg cfg(1,0x1E000000,25,4)
```
Output:
```
Value of register ConfigurationRegisterDescription(base_address=DeviceAddress(private_address=4293853184, noc_address=None, bar0_a...
0
```
Prints debug register with address 0x54
```
reg dbg(0x54)
```
Output:
```
Value of register DebugRegisterDescription(base_address=DeviceAddress(private_address=4289798144, noc_address=4289798144, bar0_add...
537329674
```
Prints names of first 10 registers that start with PACK
```
reg --search PACK*
```
Output:
```
Register names that match pattern on device 0
PACK_CONFIG01_row_ptr_section_size
PACK_CONFIG01_exp_section_size
PACK_CONFIG01_l1_dest_addr
PACK_CONFIG01_uncompress
PACK_CONFIG01_add_l1_dest_addr_offset
PACK_CONFIG01_reserved_0
PACK_CONFIG01_out_data_format
PACK_CONFIG01_in_data_format
PACK_CONFIG01_reserved_1
PACK_CONFIG01_src_if_sel
Hit printing limit. To see more results, increase the --max value.
```
Prints names of first 5 registers that start with ALU
```
reg --search ALU* --max 5
```
Output:
```
Register names that match pattern on device 0
ALU_ROUNDING_MODE_Fpu_srnd_en
ALU_ROUNDING_MODE_Gasket_srnd_en
ALU_ROUNDING_MODE_Packer_srnd_en
ALU_ROUNDING_MODE_Padding
ALU_ROUNDING_MODE_GS_LF
Hit printing limit. To see more results, increase the --max value.
```
Prints names of all registers that include word format
```
reg --search *format* --max all
```
Output:
```
Register names that match pattern on device 0
UNPACK_TILE_DESCRIPTOR0_in_data_format
UNPACK_TILE_DESCRIPTOR1_in_data_format
UNPACK_CONFIG0_out_data_format
UNPACK_CONFIG1_out_data_format
ALU_FORMAT_SPEC_REG0_SrcAUnsigned
ALU_FORMAT_SPEC_REG0_SrcBUnsigned
ALU_FORMAT_SPEC_REG0_SrcA
ALU_FORMAT_SPEC_REG1_SrcB
ALU_FORMAT_SPEC_REG2_Dstacc
PACK_CONFIG01_out_data_format
PACK_CONFIG01_in_data_format
PACK_CONFIG08_out_data_format
PACK_CONFIG08_in_data_format
PACK_CONFIG11_out_data_format
PACK_CONFIG11_in_data_format
PACK_CONFIG18_out_data_format
PACK_CONFIG18_in_data_format
```
Prints register with name UNPACK_CONFIG0_out_data_format
```
reg UNPACK_CONFIG0_out_data_format
```
Output:
```
Value of register UNPACK_CONFIG0_out_data_format on device 0 and location 0,0:
TensixDataFormat.Float32
```
Prints configuration register with index 1, mask 0x1E000000, shift 25, size 4 in tensix data format
```
reg cfg(1,0x1E000000,25,4) --type TENSIX_DATA_FORMAT
```
Output:
```
Value of register ConfigurationRegisterDescription(base_address=DeviceAddress(private_address=4293853184, noc_address=None, bar0_a...
TensixDataFormat.Float32
```
Prints debug register with address 0x54 in integer format
```
reg dbg(0x54) --type INT_VALUE
```
Output:
```
Value of register DebugRegisterDescription(base_address=DeviceAddress(private_address=4289798144, noc_address=4289798144, bar0_add...
537329674
```
Writes 18 to debug register with address 0x54
```
reg dbg(0x54) --write 18
```
Output:
```
Register DebugRegisterDescription(base_address=DeviceAddress(private_address=4289798144, noc_address=4289798144, bar0_address=None...
```
Writes 0 to configuration register with index 1, mask 0x1E000000, shift 25, size 4
```
reg cfg(1,0x1E000000,25, 4) --write 0x0
```
Output:
```
Usage:
  tensix-reg <register> [--type <data-type>] [ --write <value> ] [ -d <device> ] [ -l <loc> ] [-n <noc-id> ] [ --neo <neo-id> ]
  tensix-reg --search <register_pattern> [ --max <max-regs> ] [ -d <device> ] [ -l <loc> ] [-n <noc-id> ] [ --neo <neo-id> ]
```
Prints debug register with address 0x54 for device 0 and core at location 0,0
```
reg dbg(0x54) -d 0 -l 0,0
```
Output:
```
Value of register DebugRegisterDescription(base_address=DeviceAddress(private_address=4289798144, noc_address=4289798144, bar0_add...
18
```
Prints debug register with address 0x54 for core at location 0,0
```
reg dbg(0x54) -l 0,0
```
Output:
```
Value of register DebugRegisterDescription(base_address=DeviceAddress(private_address=4289798144, noc_address=4289798144, bar0_add...
18
```
Prints debug register with address 0x54 for device 0
```
reg dbg(0x54) -d 0
```
Output:
```
Value of register DebugRegisterDescription(base_address=DeviceAddress(private_address=4289798144, noc_address=4289798144, bar0_add...
18
```
Prints debug register 0x54 of NEO 1 (Quasar)
```
reg dbg(0x54) --neo 1
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--neo, --neo` = **\<neo-id\>**: NEO to address inside the block at the location: a NEO id, or None. Defaults to the current NEO.






## telemetry / tel

### Usage

```
telemetry [--tag=<tags>] [--list] [--diff] [--summary] [--all] [--watch=<seconds>] [-s] [-d <device-id>]
```


### Description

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


### Options

- `--tag` = **\<tags\>**: Comma separated list of telemetry tag names or IDs to read. [default: all]
- `--list`: Print a table with a row per tag and a column per device.
- `--diff`: Print only tags whose values differ between devices, apart from IDs and counters that always differ. Implies --list.
- `--summary`: Print a table with a row per device and a column per main reading, to watch many devices at once, such as all chips of a Galaxy.
- `--all`: Also print tags that the firmware does not publish or does not implement.
- `--watch` = **\<seconds\>**: Read and redraw the telemetry every given number of seconds, until Ctrl+C.
- `-s,` = **--simple**: Print simple output, without table borders.


### Examples

Read power and temperature of the current device
```
telemetry --tag vcore,tdp,tdc,asic_temperature
```
Output:
```
Device 0 · p300 · ASIC 1 · firmware 19.15.0 · AICLK 800 MHz · 52.14 °C · 30 W
      Power                    Thermal
╭───────┬────────╮ ╭──────────────────┬──────────╮
│ vcore │ 724 mV │ │ asic_temperature │ 52.14 °C │
│ tdp   │ 30 W   │ ╰──────────────────┴──────────╯
│ tdc   │ 42 A   │
╰───────┴────────╯

```
Read the clock frequencies
```
telemetry --tag aiclk,axiclk,arcclk
```
Output:
```
Device 0 · p300 · ASIC 1 · firmware 19.15.0 · AICLK 800 MHz · 52.14 °C · 30 W
       Clocks
╭────────┬─────────╮
│ aiclk  │ 800 MHz │
│ axiclk │ 960 MHz │
│ arcclk │ 800 MHz │
╰────────┴─────────╯

```
Read tags by ID or name on all devices
```
telemetry --tag 14,timer_heartbeat -d all
```
Output:
```
Device 0 · p300 · ASIC 1 · firmware 19.15.0 · AICLK 800 MHz · 51.88 °C · 30 W
      Clocks                  Firmware
╭───────┬─────────╮ ╭─────────────────┬─────────╮
│ aiclk │ 800 MHz │ │ timer_heartbeat │ 2447767 │
╰───────┴─────────╯ ╰─────────────────┴─────────╯

Device 1 · p300 · ASIC 0 · firmware 19.15.0 · AICLK 800 MHz · 53.87 °C · 30 W
      Clocks                  Firmware
╭───────┬─────────╮ ╭─────────────────┬─────────╮
│ aiclk │ 800 MHz │ │ timer_heartbeat │ 2447766 │
╰───────┴─────────╯ ╰─────────────────┴─────────╯

Device 2 · p300 · ASIC 1 · firmware 19.15.0 · AICLK 800 MHz · 53.55 °C · 29 W
      Clocks                  Firmware
╭───────┬─────────╮ ╭─────────────────┬─────────╮
│ aiclk │ 800 MHz │ │ timer_heartbeat │ 2447757 │
╰───────┴─────────╯ ╰─────────────────┴─────────╯

Device 3 · p300 · ASIC 0 · firmware 19.15.0 · AICLK 800 MHz · 56.05 °C · 31 W
      Clocks                  Firmware
...
```
Print without table borders
```
telemetry --tag aiclk,tdp -s
```
Output:
```
Device 0 · p300 · ASIC 1 · firmware 19.15.0 · AICLK 800 MHz · 52.39 °C · 30 W
    Power            Clocks

  tdp   30 W     aiclk   800 MHz


```
List tags with a column per device
```
telemetry --tag aiclk,tdp,asic_temperature --list -d all
```
Output:
```
Device 0 · p300 · ASIC 1 · firmware 19.15.0 · AICLK 800 MHz · 52.26 °C · 29 W
Device 1 · p300 · ASIC 0 · firmware 19.15.0 · AICLK 800 MHz · 54.12 °C · 30 W
Device 2 · p300 · ASIC 1 · firmware 19.15.0 · AICLK 800 MHz · 53.67 °C · 28 W
Device 3 · p300 · ASIC 0 · firmware 19.15.0 · AICLK 800 MHz · 56.17 °C · 31 W
                         Firmware telemetry
╭────┬──────────────────┬──────────┬──────────┬──────────┬──────────╮
│ ID │ Tag              │ Device 0 │ Device 1 │ Device 2 │ Device 3 │
├────┼──────────────────┼──────────┼──────────┼──────────┼──────────┤
│    │ Power            │          │          │          │          │
│  7 │ tdp              │ 29 W     │ 30 W     │ 28 W     │ 31 W     │
├────┼──────────────────┼──────────┼──────────┼──────────┼──────────┤
│    │ Thermal          │          │          │          │          │
│ 11 │ asic_temperature │ 52.26 °C │ 54.12 °C │ 53.67 °C │ 56.17 °C │
├────┼──────────────────┼──────────┼──────────┼──────────┼──────────┤
│    │ Clocks           │          │          │          │          │
│ 14 │ aiclk            │ 800 MHz  │ 800 MHz  │ 800 MHz  │ 800 MHz  │
╰────┴──────────────────┴──────────┴──────────┴──────────┴──────────╯
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.






## w

### Usage

```
write <address> <data>... [ --width=<width> ] [ --repeat=<repeat> ] [ --unsafe ] [ --register-access | --no-register-access ] [ -r <risc_name> ] [ -d <device> ] [ -l <loc> ] [ --neo <neo-id> ]
```


### Description

Writes a block of data to address 'address'.


### Arguments

- `address`: Address to write to
- `data`: One or more data values to write


### Options

- `--width` = **\<width\>**: Number of bytes per data value, or 'auto' to use the minimum power-of-2 width that fits all values. [default: auto]
- `--repeat` = **\<repeat\>**: Number of times to repeat the write, advancing the address each time. [default: 1]
- `-r` = **\<risc_name\>**: RISC core name if you want to write memory that is not exposed on NOC.
- `--unsafe`: Experts mode, allow writing everything (bypass safety checks).
- `--register-access`: Write over NOC as registers, 4 bytes at a time and without DMA.
- `--no-register-access`: Write over NOC in bulk, even outside of L1 and DRAM. If neither is given, access type is decided based on memory map.


### Examples

Write 1 word (4 bytes) to address 0
```
write 0x0 0xdeadbeef
```
Output:
```
Device 0 [0x261832091] | Location 1-2 (0,0) | Block l1 : 0x00000000 (4 bytes written)
```
Write 3 bytes to address 0
```
write 0x0 0x1 0x2 0x3
```
Output:
```
Device 0 [0x261832091] | Location 1-2 (0,0) | Block l1 : 0x00000000 (3 bytes written)
```
Write 4 bytes to address 0
```
write 0x0 0x12 0x34 --width 2
```
Output:
```
Device 0 [0x261832091] | Location 1-2 (0,0) | Block l1 : 0x00000000 (4 bytes written)
```
Write the same word to 4 consecutive addresses
```
write 0x0 0xdeadbeef --repeat 4
```
Output:
```
Device 0 [0x261832091] | Location 1-2 (0,0) | Block l1 : 0x00000000 (16 bytes written)
```
Write 1 word to brisc private data memory
```
write 0xFFB0000 0xdeadbeef -r brisc
```
Write to trisc0 private memory of NEO 1
```
write 0x0 0xdeadbeef -r trisc0 --neo 1
```
Write 1 word to address 0, 4 bytes at a time
```
write 0x0 0xdeadbeef --register-access
```
Output:
```
Device 0 [0x261832091] | Location 1-2 (0,0) | Block l1 : 0x00000000 (4 bytes written)
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
- `--loc, -l` = **\<loc\>**: Grid location. Defaults to the current location.
- `--neo, --neo` = **\<neo-id\>**: NEO to address inside the block at the location: a NEO id, or None. Defaults to the current NEO.






## write-xy / wxy

### Usage

```
wxy <addr> <data> [--repeat <repeat>] [ --register-access | --no-register-access ] [-d <device>]
wxy <noc-loc> <addr> <data> [--repeat <repeat>] [ --register-access | --no-register-access ] [-d <device>]
```


### Description

Writes a data word to address <addr> at <noc-loc>, or at the current location when <noc-loc> is omitted.


### Arguments

- `noc-loc`: Optional. X-Y or R,C noc location, or dram channel (e.g. ch3). Defaults to the current location.
- `addr`: Address to write to
- `data`: Data to write


### Options

- `--repeat` = **\<repeat\>**: Number of times to repeat the write. Default: 1
- `--register-access`: Write as registers, 4 bytes at a time and without DMA.
- `--no-register-access`: Write in bulk, even outside of L1 and DRAM. If neither is given, access type is decided based on memory map.


### Examples

Current device, current location, address 0x0
```
wxy 0x0 0x1234
```
Output:
```
Writing to device 0
1-2 (0,0) (L1) : 0x00000000 (0) <= 0x00001234 (4660)
```
Current device, explicit noc location 0,0
```
wxy 0,0 0x0 0x1234
```
Output:
```
Writing to device 0
1-2 (0,0) (L1) : 0x00000000 (0) <= 0x00001234 (4660)
```
Device 1
```
wxy 0,0 0x0 0x1234 -d 1
```
Output:
```
Writing to device 1
1-1 (0,0) (L1) : 0x00000000 (0) <= 0x00001234 (4660)
```
Command:
```
wxy 0,0 0x0 0x1234 --repeat 10
```
Output:
```
Writing to device 0
1-2 (0,0) (L1) : 0x00000000 (0) <= 0x00001234 (4660)
1-2 (0,0) (L1) : 0x00000004 (4) <= 0x00001234 (4660)
1-2 (0,0) (L1) : 0x00000008 (8) <= 0x00001234 (4660)
1-2 (0,0) (L1) : 0x0000000c (12) <= 0x00001234 (4660)
1-2 (0,0) (L1) : 0x00000010 (16) <= 0x00001234 (4660)
1-2 (0,0) (L1) : 0x00000014 (20) <= 0x00001234 (4660)
1-2 (0,0) (L1) : 0x00000018 (24) <= 0x00001234 (4660)
1-2 (0,0) (L1) : 0x0000001c (28) <= 0x00001234 (4660)
1-2 (0,0) (L1) : 0x00000020 (32) <= 0x00001234 (4660)
1-2 (0,0) (L1) : 0x00000024 (36) <= 0x00001234 (4660)
```
Write as a register
```
wxy 0,0 0x0 0x1234 --register-access
```
Output:
```
Writing to device 0
1-2 (0,0) (L1) : 0x00000000 (0) <= 0x00001234 (4660)
```


### Common options

- `--device, -d` = **\<device-id\>**: Device ID. Defaults to the current device.
