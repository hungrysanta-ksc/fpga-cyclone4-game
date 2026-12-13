# SPDX-License-Identifier: MIT
"""Drive a 1193 endpoint and the production candidate through the same serial pins."""
import argparse
from pathlib import Path
import tempfile
from measure_nes_aperture1164 import run_process, ROOT
from test_nes_board1192 import QUESTA, plan_bench


def verify(old, new, out):
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix='e01194-') as directory:
        work = Path(directory)
        ref = work / 'reference.sv'
        original = (old / 'nes_sink_spi165.sv').read_text()
        assert original.count('module nes_sink_spi165(') == 1
        ref.write_text(original.replace('module nes_sink_spi165(', 'module nes_sink_spi_before1194('))
        tb = ROOT / 'tests/nes-functional/e0_retire1194_tb.sv'
        run_process(QUESTA / 'vlib.exe', ['work'], work, out / 'lib.log')
        run_process(QUESTA / 'vlog.exe', ['-sv', ref, old / 'nes_e0_image1184.sv',
                    new / 'nes_e0_store1194.sv', new / 'nes_sink_spi165.sv', tb], work, out / 'compile.log')
        log = run_process(QUESTA / 'vsim.exe', ['-c', '-L', 'altera_mf_ver', 'e0_retire1194_tb',
                    '-do', 'onerror {quit -code 1}; run -all; quit -f'], work, out / 'sim.log')
        if 'PASS1194 E0 immutable snapshot' not in log:
            raise RuntimeError(f'E0 equivalence failed, see {out}')
        plan = plan_bench(work)
        sources = [new / (name + '.sv') for name in
                   ('nes_domain_reset124', 'nes_native_mailbox206', 'nes_e9_scan914', 'nes_plan_batch206')]
        run_process(QUESTA / 'vlog.exe', ['-sv', *sources, plan], work, out / 'plan-compile.log')
        for phase in (0, 1):
            args = ['+SHIFT'] if phase else []
            log = run_process(QUESTA / 'vsim.exe', ['-c', '-t', '1ps', 'plan569_tb', *args,
                              '-do', 'onerror {quit -code 1}; run -all; quit -f'],
                              work, out / f'plan-{phase}.log')
            if 'PASS569' not in log:
                raise RuntimeError(f'Alternate tile-tag RAM replay failed in phase {phase}')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for value in ('reference', 'board', 'out'):
        p.add_argument(value, type=Path)
    args = p.parse_args()
    verify(args.reference.resolve(), args.board.resolve(), args.out.resolve())
