# SPDX-License-Identifier: MIT
"""Bind the 1193 resource comparison to staged sources and both Fitter reports."""
import argparse
import json
import re

from pathlib import Path
from report_nes_board1192 import hardware
from report_nes_shared1191 import digest


def source_hashes(build):
    board = build / 'inputs'
    return {p.relative_to(board).as_posix(): digest(p) for p in board.rglob('*') if p.is_file()}


def row_resources(build):
    result = hardware(build)
    report = (build / 'output_files/board.map.rpt').read_text(errors='replace')
    for name in ('nes_row_cart1187:delta', 'nes_row_scan1188:scanner', 'nes_native_queue1191:native_records'):
        row = next(line for line in report.splitlines() if re.match(r'; +\|' + name + r'\| +;', line))
        fields = row.split(';')[2:5]
        result['map_entity_inclusive'][name] = {
            key: int(value.strip().split()[0]) for key, value in zip(('comb', 'ff', 'ram_bits'), fields, strict=True)}
    return result


def report(baseline, candidate, differential):
    old, new = row_resources(baseline), row_resources(candidate)
    before, after = source_hashes(baseline), source_hashes(candidate)
    assert before.keys() == after.keys()
    changed = {name: after[name] for name in after if before[name] != after[name]}
    assert set(changed) == {'nes_row_cart1187.sv', 'nes_row_spool1189.sv',
                            'nes_row_scan1188.sv', 'nes_native_queue1191.sv'}
    map_report = (candidate / 'output_files/board.map.rpt').read_text(errors='replace')
    ram = next(line.strip() for line in map_report.splitlines()
               if 'nes_row_spool1189:spool|' in line and 'ALTSYNCRAM' in line and '; M9K' in line)
    errors = [line.strip() for line in (candidate / 'output_files/board.fit.rpt').read_text(errors='replace').splitlines()
              if re.match(r'Error \([0-9]+\)', line.strip())]
    log = (differential / 'vsim.log').read_text(errors='replace')
    span_result = next(line.strip('# ') for line in log.splitlines() if 'PASS1193 row scanner exact bus/changes' in line)
    assert 'Errors: 0, Warnings: 0' in log
    return {'reference': old, 'candidate': new, 'changed_sources_sha256': changed,
            'shared_spool_ram_map': ram, 'fit_errors': errors,
            'scanner_cycle_comparison': {'result': span_result, 'sha256': digest(differential / 'vsim.log')},
            'comb_saved': old['comb'][0] - new['comb'][0],
            'constrained_routed_sta_available': new['routed_sta_sha256'] is not None}


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('baseline', type=Path)
    p.add_argument('candidate', type=Path)
    p.add_argument('scanner_differential', type=Path)
    p.add_argument('out', type=Path)
    args = p.parse_args()
    result = report(args.baseline, args.candidate, args.scanner_differential)
    args.out.write_bytes((json.dumps(result, indent=2) + '\n').encode())
