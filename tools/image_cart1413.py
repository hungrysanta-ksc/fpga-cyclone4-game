# SPDX-License-Identifier: MIT
"""Build and verify only the selected 1413 images, e.g. n19r=n19c v26=v26c."""
import csv
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import image_nes_slots1300 as pgm
from package_boards1311 import decode, encode, sha, timing
from play_cart1413 import OUT


TRIALS = dict(mxr='mxr05', m5f='w04', n19r='n19e', v26='v26c', cool='cool02')


def check_sram(tree, fit, result):
    path = fit/'sram.tsv'
    if tree in ('mxr', 'v26', 'n163'):
        # These builds use only the PSRAM pins. Older scripts omit the
        # empty TSV. Check the actual fitted sources before accepting that.
        src = fit/'inputs'/('nes_live_joint.sv' if tree in ('mxr', 'n163') else 'fxpak_nes_screen137_top.sv')
        text = re.sub(r'\s+', '', re.sub(r'//[^\n]*', '', src.read_text()))
        for name, value in [('RAM_ADDR', '0'), ('RAM_OE', '1'), ('RAM_WE', '1'),
                            ('RAM_DATA', "8'hzz" if tree == 'v26' else "sram_drive?sram_data:8'hzz")]:
            assert f'assign{name}={value};' in text, (src, name)
        if tree in ('mxr', 'n163'):
            assert 'assignsram_drive=0;' in text
        assert not path.exists() or len(path.read_text().splitlines()) == 1
        result['sram'] = 'inactive, output enables tied off in fitted sources'
        return
    with path.open(newline='') as f:
        rows = list(csv.DictReader(f, delimiter='\t'))
    assert {r['corner'] for r in rows} == set(result['io'])
    for corner in result['io']:
        for direction in ('input', 'output'):
            for check in ('setup', 'hold'):
                pins = {r['from' if direction == 'input' else 'to'] for r in rows
                        if (r['corner'], r['group'], r['check']) == (corner, direction, check)}
                assert {f'RAM_DATA[{i}]' for i in range(8)} <= pins, (corner, direction, check)
    result['sram_pin_paths'] = len(rows)


def image(tree, trial, arm=OUT/'arm02'):
    assert tree in TRIALS and re.fullmatch('[a-z0-9]+', trial)
    return validate_image(tree, OUT/trial, arm)


def validate_image(tree, final, arm):
    assert tree in TRIALS
    trial = final.name
    fit = final/'fit'
    source = final/tree
    inputs = fit/'inputs'
    def files(root):
        return {p.relative_to(root) for p in root.rglob('*') if p.is_file()}
    selected = files(source)
    assert selected and selected == files(inputs)
    for f in selected:
        assert (source/f).read_bytes() == (inputs/f).read_bytes(), f
    result = timing(fit)
    result['inputs_checked'] = len(selected)
    check_sram(tree, fit, result)
    raw = (fit/'board.rbf').read_bytes()
    blob = encode(raw)
    assert raw and decode(blob) == raw and len(blob) <= 1048576
    with TemporaryDirectory(prefix='nes1413-') as tmp, patch.object(pgm, 'LINK', arm), patch.object(sys, 'argv', []):
        work = Path(tmp)
        (work/'board.rbf').write_bytes(raw)
        (work/'nes-m4b.bi3').write_bytes(blob)  # programmer fixture filename
        pgm.check(work)
        proof = json.loads((work/'programmer/result.json').read_text())
        assert proof['passed'] and proof['image_sha256'] == sha(blob) and proof['rbf_sha256'] == sha(raw)
    result.update(rbf_sha256=sha(raw), image_sha256=sha(blob), image_bytes=len(blob),
                  programmer_sha256=proof['programmer_sha256'],
                  programmer='linked source FatFS and RLE, simulated GPIO')
    (final/f'nes-{tree}.bi3').write_bytes(blob)
    (final/'verified.json').write_text(json.dumps(result, indent=2)+'\n')
    print('PASS', tree, trial, len(blob), result['min_slack_ns'], flush=True)
    return result


if __name__ == '__main__':
    for spec in sys.argv[1:] or TRIALS:
        name, _, folder = spec.partition('=')
        image(name, folder or TRIALS[name])
