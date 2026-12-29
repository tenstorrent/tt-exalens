# SPDX-FileCopyrightText: © 2025 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0

from test.ttexalens.unit_tests.core_simulator import RiscvCoreSimulator
from ttexalens.hardware import riscv_program_writer


class RiscvProgramWriter(riscv_program_writer.RiscvProgramWriter):
    """Class to write programs to a RISC-V core for testing purposes."""

    def __init__(self, core_simulator: RiscvCoreSimulator):
        # Wormhole/Blackhole have an ebreak hardware bug: the fetch pipeline prefetches (and on
        # resume re-runs) the instructions following an ebreak, so those must be NOPs. The compiler
        # emits this workaround via -mtt-fix-whbhebreak (8 trailing NOPs); hand-written programs must
        # do the same. Other architectures don't need the padding.
        device = core_simulator.device
        super().__init__(core_simulator.code_start_address, 8 if device.is_wormhole() or device.is_blackhole() else 0)
        self.core_simulator = core_simulator

    def write_program(self):
        # Mitigation for firmware corrupting L1 in ETH block on wormhole
        # Since we can't change code start address for erisc we always
        # start program with jump to code start address we want
        l1 = self.core_simulator.risc_debug.baby_risc_info.l1
        if self.core_simulator.program_start_offset is not None:
            noc_code_start_address = l1.translate_to_noc_address(self.core_simulator.code_start_address)
            assert noc_code_start_address is not None
            self.core_simulator.write_data_checked(
                noc_code_start_address, self.generate_jal(self.core_simulator.program_start_offset)
            )
        noc_program_base_address = l1.translate_to_noc_address(self.core_simulator.program_base_address)
        assert noc_program_base_address is not None
        self.core_simulator.write_data_checked(noc_program_base_address, self.instructions)
