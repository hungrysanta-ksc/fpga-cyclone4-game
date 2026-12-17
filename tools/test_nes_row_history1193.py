# SPDX-License-Identifier: MIT
"""Compare the 1193 rolling span checker to the 1192 mask algorithm, edge by edge."""
import argparse
from pathlib import Path
import tempfile

from measure_nes_aperture1164 import ROOT, run_process
from test_nes_board1192 import QUESTA


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('control', type=Path, help='1192 mask algorithm with 1193 row RAM (fit02/inputs)')
    p.add_argument('candidate', type=Path)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix='row-history1193-') as temp:
        wd = Path(temp)
        source = 'nes_row_scan1188.sv'
        text = (args.control / source).read_text()
        assert text.count('module nes_row_scan1188(') == 1
        control = wd / 'reference_scan1192.sv'
        control.write_text(text.replace('module nes_row_scan1188(', 'module reference_scan1192('))
        run_process(QUESTA / 'vlib.exe', ['work'], wd, output / 'vlib.log')
        run_process(QUESTA / 'vlog.exe', ['-sv', control, (args.candidate / source).resolve(),
                    ROOT / 'tests/nes-functional/row_history1193_tb.sv'], wd, output / 'vlog.log')
        result = run_process(QUESTA / 'vsim.exe', ['-c', '-do', 'run -all; quit -f',
                             'row_history1193_tb'], wd, output / 'vsim.log')
        if 'PASS1193 row scanner exact bus/changes' not in result:
            raise ValueError(output / 'vsim.log')
