# SPDX-License-Identifier: MIT
"""Audit the shipped 1451 pair against the local fits before changing CHR reuse.

No game data required. Report paths are relative to probes. Alternate roots
contain the fitted HDL and a separately assembled 65816 receiver image.
"""
from hashlib import sha256
from pathlib import Path
import json
import re
from zipfile import ZipFile

from nes_cf68_pair_preflight import decode

ROOT = Path(__file__).resolve().parents[2] / 'probes'
PRIOR = ROOT / 'nes-window1451'
OUT = ROOT / 'nes-window1452'
# Track actual fitter outputs, not the source folders of discarded candidates.
PATHS = {
    'chrram': '1443/retail/fit', '191': 'cart1092/route-191', 'tb': 'cart1092/route-tb',
    'ex5': 'cart1092/route-ex5', 'vrc6': 'cart1092/route-vrc6', 'ex5r': 'cart1098/fit03',
    'n163': '1442/n163/fit', 'm4b': '1300/image', 'm12': 'cart1120/fit-m12',
    'm5d': '1438/m5d/fit', 't48u': '1324/trial01/fit', 'f7u': '1333/trial02/fit',
    'ms': '1334/trial02/fit', 'sxu': '1436/sxu/route', 'mdu': '1436/mdu/route',
    'm5u': '1450/battle/fit02', 'sh2u': '1436/sh2u/route', 'axd': '1418/sync/fit',
    'mxr': '1413/mxr05/fit', 'm5w': '1438/m5w/fit', 'v2u': '1355/trial04/fit',
    'bnd': '1408/band01/fit', 'x5u': '1436/x5u/route', 'm36': '1426/astro/guard/fit',
    'v47': '1362/trial04/fit', 'cs1': '1428/center/fit', 'mn4': '1430/mn4-active/fit',
    'fk': '1438/fk/fit', 'b153': '1410/b15301/fit', 'm5j': '1438/m5j/fit',
    'm5a': '1436/m5a/route', 'm5f': '1443/m5f/fit', 'n19r': '1442/n19r/fit',
    'v26': '1413/v26c/fit', 'cool': '1450/palace/fit02', 'jh': '1426/sai/visible/fit',
    'v73': '1424/cv01/fit', 'gim': '1446/gim/fit2', 'jbr': '1448/jbr/fit',
    'lag': '1447/lag/fit', 'jbk': '1451/jbr/fit07',
}
ROUTED = {'sxu': '1336/trial03', 'mdu': '1337/trial02',
          'sh2u': '1339/trial01', 'x5u': '1360/trial02', 'm5a': '1409/m5a01'}


def sha(data):
    return sha256(data).hexdigest()


def rel(p):
    return p.relative_to(ROOT).as_posix()


def routes(mode):
    path = PRIOR / 'beta' / mode / 'link/src'
    menu = (path / 'nes_menu_diagnostic.c').read_text()
    flags = (path / 'nes_h1_stm32.c').read_text()
    names = re.search(r'boards\[\]="(.*?)"', menu)[1].replace(r'\000', '\0')
    offsets = re.search(r'path_offset\[\d+\]=\{(.*?)\}', menu)[1].split(',')
    values = re.search(r'flags\[\]=\{([0-9,]+)\}', flags)[1].split(',')
    assert len(offsets) == len(values) == 77
    result = {k: {} for k in PATHS}
    excluded = {}
    for ident, (offset, val) in enumerate(zip(offsets, values), 0x7c):
        key = names[int(offset):].split('\0')[0]
        if key not in result:
            excluded[hex(ident)] = key
        else:
            result[key][hex(ident)] = bool(int(val) & 4)
    assert excluded == {'0x9a': 'uorom', '0xa5': 'unv'}
    assert all(result.values())
    return result, excluded


def classify(key, src):
    snap = (src / 'nes_chr_snapshot.sv').read_text()
    live = (src / 'nes_live_joint.sv').read_text()
    if 'assign clean_pages=0;' in snap:
        assert all(t in snap for t in ('assign frame_unchanged=0;', 'assign fine_receipt=0;'))
        memory = (src / 'nes_checkpoint_memory.sv').read_text()
        assert 'assign invalid=changed;' in memory and 'stable=valid && !changed' in memory
        assert 'assign changed_group=ppu_address[12:7];' in memory
        return 'fixed_all_dirty', 'Use physical 1 KiB masks with invalid, start and discard as in M5W 1438.'
    if 'assign clean_pages=~captured;' in snap:
        return 'external_page_mask', 'Already uses physical writes folded into eight 1 KiB bits.'
    if 'assign clean_pages={8{!captured}};' in snap:
        assert 'assign invalid=update || switch_bank;' in (src / 'nes_checkpoint_memory.sv').read_text()
        return 'mapped_window', 'Keep bank change invalidation in addition to writes.'
    if 'assign clean_pages={8{chr_unchanged}};' in live:
        if key == 'ex5r':
            assert 'unchanged<=!dirty && !store;' in snap
            assert 'chr[14:0]' in (src / 'cart_nrom.sv').read_text()
            return 'whole_writable', '32 KiB CHR RAM. No immutable ROM region. A finer mask needs the physical store address and new RTL.'
        width, base = {'191': (11, '20000'), 'sh2u': (12, '3b000')}[key]
        assert f".WIDTH({width}),.BASE(18'h{base})" in live
        assert 'frame_unchanged<=!modified' in snap
        cart = (src / 'cart_nrom.sv').read_text()
        if key == '191':
            assert "22'h220000" in cart and "22'h01ffff" in cart
        else:
            assert "6'd59" in cart and "v[7:2]>=58" in cart
        return 'mixed_whole', (f'Writable addresses 0x{base}..0x{int(base,16)+(1 << width)-1:x}. '
                               'Preserve ROM tags outside this physical page. Further splitting requires new RTL.')
    if 'assign {fine_receipt,clean_pages}=receipt1386;' in live:
        return 'mixed_receipt', 'Mixed mapping already reports changed regions.'
    assert 'clean_pages<=narrow?' in snap, key
    return 'group_or_page', 'Already uses narrow group or page mask.'


def resolve(k, mode):
    path = '1443/diag/fit' if (mode, k) == ('debug', 'chrram') else PATHS[k]
    d = ROOT / ('nes-' + (path if path.startswith('cart') else 'window' + path))
    raw = (d / 'board.rbf').read_bytes()
    src = d / 'inputs'
    if k in ROUTED:
        src = ROOT / ('nes-window' + ROUTED[k]) / 'fit/inputs'
        meta = json.loads((d.parent / 'checked.json').read_bytes())
        assert meta['base'] == ROUTED[k] and meta['after'] == sha(raw)
        assert meta['before'] == sha((src.parent / 'board.rbf').read_bytes())
        assert meta['receiver'] == sha(bytes.fromhex((d.parent / 'client/sink-program.hex').read_text()))
    elif k == 'm4b':
        src = d.parent / 'fit01/inputs'
        assert (d / 'board.sof').read_bytes() == (src.parent / 'output_files/board.sof').read_bytes()
    assert src.is_dir(), k
    return d, src, raw


def main():
    profiles, excluded = routes('release')
    assert (profiles, excluded) == routes('debug')
    results = {}
    # Both manifests must describe exactly the payloads found in the ZIP.
    manifests = {}
    for mode in ('release', 'debug'):
        with ZipFile(PRIOR / 'handoff' / f'NES-1451-{mode.upper()}-SD-ROOT.zip') as z:
            m = json.loads(z.read('manifest.json'))['files']
            entries = {n[12:-4]: n for n in z.namelist() if n.startswith('sd2snes/nes-') and n.endswith('.bi3')}
            assert set(entries) == set(PATHS)
            manifests[mode] = {}
            for k, filename in entries.items():
                data = z.read(filename)
                h = sha(data)
                assert h == m[filename[8:]]
                manifests[mode][k] = h
                if mode == 'debug' and manifests['release'][k] == h:
                    continue
                d, src, raw = resolve(k, mode)
                assert decode(data) == raw, k
                ident = profiles[k]
                writable = [i for i, v in ident.items() if v]
                if writable:
                    kind, note = classify(k, src)
                else:
                    kind, note = 'immutable', 'ARM cartridge flags do not select the writable CHR invalidation path.'
                rec = dict(bi3_sha256=h, rbf_sha256=sha(raw), rbf=rel(d / 'board.rbf'),
                           inputs=rel(src), tracking=kind)
                if mode == 'release':
                    results[k] = dict(file=filename, ids=list(ident), pattern_ram=writable, policy=note, **rec)
                else:
                    assert results[k]['tracking'] == kind
                    results[k]['debug_override'] = rec
    distinct = [k for k in PATHS if manifests['release'][k] != manifests['debug'][k]]
    assert distinct == ['chrram']
    writable = [k for k,v in results.items() if v['pattern_ram']]
    missed = [k for k,v in results.items() if v['tracking'] == 'fixed_all_dirty']
    assert len(writable) == 21 and missed == ['jbk']
    report = dict(edition=1451, scope='Baseline ARM flags and matched image sources. Not an FPS or runtime trace.',
                  images=len(results), distinct_debug=distinct, writable_images=len(writable),
                  writable_ids=sum(len(v['pattern_ram']) for v in results.values()),
                  excluded_unshipped_ids=excluded, fixed_all_dirty=missed, boards=results)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'survey.json').write_bytes((json.dumps(report, sort_keys=True, indent=2)+'\n').encode())
    print('PASS',len(results),'images',len(writable),'writable',report['writable_ids'],'IDs',missed)


if __name__ == '__main__':
    main()
