# SPDX-License-Identifier: MIT
"""Trace the 1456 packaged NES images to the ROM grant wiring in their FIT inputs.

Run with the local probes archive. This checks provenance and wiring only.
An unguarded path does not imply every game or save triggers a restore failure.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

from nes_cf68_pair_preflight import decode

ROOT = Path(__file__).resolve().parents[1]
# FIT inputs, not the current mutable board generators. CHRRAM had two builds.
FITS = {
    '191': 'nes-cart1092/route-191',
    'axd': 'nes-window1418/sync/fit',
    'b153': 'nes-window1410/b15301/fit',
    'bnd': 'nes-window1408/band01/fit',
    'chrram': 'nes-window1443/retail/fit',
    'cool': 'nes-window1450/palace/fit02',
    'cs1': 'nes-window1428/center/fit',
    'ex5': 'nes-cart1092/route-ex5',
    'ex5r': 'nes-cart1098/fit03',
    'f7u': 'nes-window1333/trial02/fit',
    'fk': 'nes-window1438/fk/fit',
    'gim': 'nes-window1446/gim/fit2',
    'jbk': 'nes-window1454/jbr/fit01',
    'jbr': 'nes-window1448/jbr/fit',
    'jh': 'nes-window1426/sai/visible/fit',
    'lag': 'nes-window1456/hdma/fit',
    'm12': 'nes-cart1120/fit-m12',
    'm36': 'nes-window1426/astro/guard/fit',
    'm4b': 'nes-window1300/fit01',
    'm5a': 'nes-window1409/m5a01/fit',
    'm5d': 'nes-window1438/m5d/fit',
    'm5f': 'nes-window1443/m5f/fit',
    'm5j': 'nes-window1438/m5j/fit',
    'm5u': 'nes-window1450/battle/fit02',
    'm5w': 'nes-window1438/m5w/fit',
    'mdu': 'nes-window1337/trial02/fit',
    'mn4': 'nes-window1430/mn4-active/fit',
    'ms': 'nes-window1334/trial02/fit',
    'mxr': 'nes-window1413/mxr05/fit',
    'n163': 'nes-window1442/n163/fit',
    'n19r': 'nes-window1442/n19r/fit',
    'sh2u': 'nes-window1339/trial01/fit',
    'sxu': 'nes-window1336/trial03/fit',
    't48u': 'nes-window1324/trial01/fit',
    'tb': 'nes-cart1092/route-tb',
    'v26': 'nes-window1413/v26c/fit',
    'v2u': 'nes-window1355/trial04/fit',
    'v47': 'nes-window1362/trial04/fit',
    'v73': 'nes-window1424/cv01/fit',
    'vrc6': 'nes-cart1092/route-vrc6',
    'x5u': 'nes-window1360/trial02/fit',
}
ECO1436 = {'sxu', 'mdu', 'sh2u', 'x5u', 'm5a'}


def digest(data):
    return sha256(data).hexdigest()


def require(ok, context):
    if not ok:
        raise ValueError(context)


def check_image(probes, name, fit, image):
    base = probes / fit
    inputs = base / 'inputs'
    live = (inputs / 'nes_live_joint.sv').read_bytes()
    service = (inputs / 'nes_rom_service.sv').read_bytes()
    gates = re.findall(rb'\.rom_ready\(([^)]+)\),\.rom_request\(rom_request\)', live)
    require(gates in ([b'rom_ready'], [b'rom_ready && !state_sleep']), fit + ' ROM grant')
    guarded = gates[0] != b'rom_ready'
    require(b'.sleeping(state_sleep)' in live and live.count(b'state_sleep') == 2 + guarded
            and b'assign rom_request=!reset && !fault && rom_ready &&' in service
            and b'state_sleep' not in service, fit + ' checkpoint or ROM service')
    record = dict(fit=fit, live_sha256=digest(live), service_sha256=digest(service),
                  bi3_sha256=digest(image))
    raw = base / 'board.rbf'
    report = base / 'board.fit.summary'
    if name == 'm4b':
        # Programmer conversion was performed outside the fitted project.
        raw = probes / 'nes-window1300/image/board.rbf'
        report = base / 'output_files/board.fit.summary'
        require((raw.parent / 'board.sof').read_bytes() == (report.parent / 'board.sof').read_bytes(),
                fit + ' SOF')
    elif name in ECO1436:
        # Only the 65816 receiver ROM changed. Bind both sides of that ECO.
        eco = probes / 'nes-window1436' / name
        change = json.loads((eco / 'checked.json').read_bytes())
        require(fit == 'nes-window' + change['base'] + '/fit'
                and digest(raw.read_bytes()) == change['before']
                and record['bi3_sha256'] == change['image'], fit + ' ECO base')
        raw = eco / 'route/board.rbf'
        require(digest(raw.read_bytes()) == change['after'], fit + ' ECO result')
        record['pre_eco_rbf_sha256'] = change['before']
    rbf = raw.read_bytes()
    require(decode(image) == rbf, fit + ' packaged RBF')
    record.update(rbf=raw.relative_to(probes).as_posix(), rbf_sha256=digest(rbf))
    if fit.startswith('nes-cart'):
        # Six older routes retain their RBF and inputs with tracked FIT evidence.
        edition = fit.split('/')[0]
        data = json.loads((ROOT / 'analysis' / (edition + '.json')).read_bytes())
        info = data['board'] if 'board' in data else data['boards'][name]
        require(info['rbf_sha256'] == record['rbf_sha256'] and info['min_slack_ns'] >= 0,
                fit + ' archived report')
        record['fit_evidence'] = edition
    else:
        summary = report.read_bytes()
        require(b'Fitter Status : Successful' in summary, fit + ' fitter')
        record['fit_summary_sha256'] = digest(summary)
    return guarded, record


def audit(probes):
    boards = {}
    for mode in ('release', 'debug'):
        path = probes / 'nes-window1456/handoff' / f'NES-1456-{mode.upper()}-SD-ROOT.zip'
        with ZipFile(path) as package:
            files = json.loads(package.read('manifest.json'))['files']
            expected = {f'nes-{key}.bi3' for key in FITS}
            require({n for n in files if n.startswith('nes-')} == expected, mode + ' manifest')
            require(sorted(n for n in package.namelist() if n.startswith('sd2snes/nes-'))
                    == sorted('sd2snes/' + n for n in expected), mode + ' archive')
            for name, fit in FITS.items():
                filename = f'nes-{name}.bi3'
                image = package.read('sd2snes/' + filename)
                require(files[filename] == digest(image), mode + ' ' + filename)
                if mode == 'debug' and name == 'chrram':
                    fit = 'nes-window1443/diag/fit'
                guarded, record = check_image(probes, name, fit, image)
                board = boards.setdefault(name, dict(guarded=guarded))
                require(board['guarded'] == guarded, name + ' inconsistent modes')
                if record != board.get('release'):
                    board[mode] = record
    return dict(build=1456, image_count=len(boards),
                guarded=sorted(n for n, b in boards.items() if b['guarded']),
                unguarded=sorted(n for n, b in boards.items() if not b['guarded']),
                boards=boards)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probes', type=Path, default=ROOT.parent / 'probes')
    probes = parser.parse_args().probes
    result = audit(probes)
    out = probes / 'nes-window1457' / 'audit.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes((json.dumps(result, separators=(',', ':')) + '\n').encode())
    print('1456 checked', result['image_count'], 'guarded', len(result['guarded']),
          'unguarded', len(result['unguarded']))
