# SPDX-License-Identifier: MIT
"""Check AXD SPI endpoints inside the existing Questa FLOAT wrapper.

Usage: python tools/spi_fps1414.py [trial]
The default source is probes/nes-window1414/edge/axd. This tests the
pin protocol with RTL delays only. It does not model physical pad timing.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from loader_cart1102 import run as simulate


REPO = Path(__file__).resolve().parents[1]
OUT = REPO.parent / 'probes' / 'nes-window1414'
PARTS = ('nes_run_observer134', 'nes_domain_reset124', 'nes_sink_spi165',
         'nes_plan_spi200', 'nes_native_spi165', 'nes_geometry_sender653',
         'nes_input_times1035')


def run(trial='edge', *, family='axd', base=OUT):
    root = base / trial
    source = root / family
    bench = REPO / 'tests' / 'nes-functional' / 'spi1277_tb.sv'
    tb = bench.read_text(encoding='utf-8')
    report = root / 'spi1414'
    report.mkdir(parents=True, exist_ok=True)
    hashes = {bench.name: sha256(bench.read_bytes()).hexdigest()}
    # Stage only the exact seven selected files. The compiler can reject
    # Unicode path components in a Windows checkout.
    with TemporaryDirectory(prefix=f'{family}-spi-') as tmp:
        board = Path(tmp)
        for part in PARTS:
            name = part + '.sv'
            data = (source / name).read_bytes()
            (board / name).write_bytes(data)
            hashes[name] = sha256(data).hexdigest()
        log = simulate('spi', board, 'spi1277_tb', tb, ' '.join(PARTS),
                       OUT=report, timeout=300)
    expected = [(p, 190476 if p < 8 else 95238) for p in range(16)]
    seen = [(int(p), int(half)) for p, half in
            re.findall(r'^# PASS phase=(\d+) half_ps=(\d+)', log, re.M)]
    if seen != expected or '# Errors: 0,' not in log:
        raise RuntimeError(f'{family} SPI phases {seen}, see {report / "spi-vsim.log"}')
    result = dict(trial=trial, board=family, sources=hashes, phases=seen,
                  half_period_unit='ps', commands='D0 D1 D2 D3 E0 E1 E8 E9 EA',
                  checks='D1 252B, E1 256B, CRC rejection, MISO, credit, receipt, retire',
                  scope='2.625 and 5.25 MHz RTL pin protocol only, eight skews each')
    (report / 'result.json').write_bytes((json.dumps(result, indent=2)+'\n').encode())
    print(f'PASS {family.upper()} 2.625/5.25 MHz SPI, 16 phases', flush=True)
    return result


if __name__ == '__main__':
    run(*sys.argv[1:])
