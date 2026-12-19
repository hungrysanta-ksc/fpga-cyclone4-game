"""Audit existing NES 1325 images, archived inputs and ARM routing. No synthesis."""
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import re
from zipfile import ZipFile
from zlib import crc32

from check_boards1317 import Machine, drive, fat16, classify
from audit_boards1318 import PROBES, REPORT, inputs, sha, decode
import audit_boards1318 as old

new = {'v4u': 1325, 't48u': 1324, 'b159u': 1323, 'm4u': 1322}
records = {n: json.loads((REPORT / f'nes-boards{n}.json').read_bytes()) for n in new.values()}
names = [f[4:-4] for f in records[1325]['installed_images']]


def folder(k, mode='debug'):
    if k not in new:
        return old.directory(k, mode)
    n = new[k]
    return PROBES / f'nes-window{n}' / records[n]['core_trial'] / 'fit'


def path(k, f):
    return folder(k) / 'inputs' / f


def samples(mode):
    root = PROBES / 'nes-window1325/arm01' / mode / 'link/src'
    assert sha((root / 'obj-nes-100/firmware.stm').read_bytes()) == records[1325]['arm'][mode]['sha256']
    c = Machine(root, fat16())
    result = defaultdict(list)
    for directory in ('test', 'nes2', 'nes3', 'nes4', 'nes5', 'nes6', 'fixed1'):
        for f in sorted((Path.home() / 'Downloads' / directory).glob('*.nes')):
            raw = f.read_bytes()
            ident = classify(c, raw[:16], len(raw)) if len(raw) >= 16 else None
            if not ident:
                result['unsupported'].append(f.name)
                continue
            m = Machine(root, drive(raw))
            m.u.mem_map(0xe000e000, 4096)
            ptr = m.sym['file_lfn']
            m.u.mem_write(ptr, b'0:/test.nes\0')
            fn, = [k for k in m.sym if k.startswith('nes_menu_select_rom')]
            assert m.call(fn, ptr) == 1 and m.u.mem_read(m.sym['nes_board_id'], 1)[0] == ident
            route = bytes(m.u.mem_read(m.sym['nes_board_file'], 32)).split(b'\0')[0].decode()
            assert route.startswith('/sd2snes/nes-') and route.endswith('.bi3')
            name = route.split('nes-')[-1][:-4]
            assert name in names
            result[name].append((f.name, ident, len(raw), crc32(raw)))
    return result

groups = {
    '01-latch': 'ax256 uorb',
    '02-wider-latch': 'ux512',
    '03-mmc1-rom': 's1rom ser32',
    '04-mmc3-small': 'm4tv tf',
    'split-vrc4': 'v23l vrc4d',
    'split-fme7': 'fm1 fme',
    'split-mmc1': 'm1 su',
    'split-mmc3': 'm4sh',
    'save-layout': 'sx sx16',
    'mixed-page': 'm165 m165x',
    'performance-control': 'm4b m4-32',
    'mmc5-size': 'm5 m5s',
    'mmc5': 'ex5 ex5w ex5r ex5s m5d m5z m5g m5p',
    'extended-mmc3': '191 192 m12',
    'discrete': 'nr0 m3 cn128 cd11',
    'other-latches': 'm7 unh',
    'ram-and-mirror': 'chrram chrrom hkrom tb',
    'other-vrc': 'm21 vrc2a vrc6 vrc7b',
    'bandai': 'b16e f16 b159u',
    'latch-decode': 'm10 m190',
    'distinct': 'n163',
    'already-shared': 'm4u mx195u t48u v4u',
}
focus = ('ax256 uorb','uorb ux512','s1rom ser32','m4tv tf','v23l vrc4d',
         'fm1 fme','m1 su','m4sh tf','m4b m4-32','sx sx16','m165 m165x',
         'v23l vrc7b','m7 ax256','unh uorb','m10 m190','m5 m5s','m5g m5p','ex5s ex5w')


def resource(k):
    if k not in new:
        return old.resources(k)
    fit=records[new[k]]['fit']
    assert sha((folder(k)/'board.rbf').read_bytes())==fit['rbf_sha256']
    return dict(record=f'nes-boards{new[k]}',**{f:fit[f] for f in ('LE','LAB','M9K','min_slack_ns')})


def audit():
    assert sorted(k for g in groups.values() for k in g.split())==sorted(names)
    assert len(set(names))==57
    board={}
    for k in names:
        words=re.search(r'\bWORDS\s*=\s*(\d+)\s*;',path(k,'nes_checkpoint_spi.sv').read_text())
        board[k]=dict(**resource(k),spi_words=int(words[1]) if words else None,
                      group=next(g for g,v in groups.items() if k in v.split()))
    modes={}
    decoded={}
    sources={}
    reference=None
    for mode in ('debug', 'release'):
        meta=records[1325]['archives'][mode]
        archive=PROBES/'nes-window1325'/'handoff'/meta['zip']
        assert sha(archive.read_bytes())==meta['sha256']
        trees={}
        with ZipFile(archive) as z:
            manifest=json.loads(z.read('manifest.json'))['files']
            assert sorted(f[8:] for f in z.namelist() if re.fullmatch('sd2snes/nes-.*[.]bi3',f))==sorted(records[1325]['installed_images'])
            for k in names:
                f=f'nes-{k}.bi3'
                blob=z.read('sd2snes/'+f)
                digest=sha(blob)
                assert digest==manifest[f]
                if digest not in decoded:
                    decoded[digest]=sha(decode(blob))
                d=folder(k,mode)
                rbf=d.parent/'image/board.rbf' if k=='m4b' else d/'board.rbf'
                assert decoded[digest]==sha(rbf.read_bytes()),(mode,k)
                if d not in sources:
                    sources[d]=inputs(d)
                trees[k]=sources[d]
                board[k][mode]=dict(image=digest,bytes=len(blob),sink=trees[k]['sink-program.hex'])
        assert len({b[mode]['image'] for b in board.values()})==57
        assert sum(b[mode]['bytes'] for b in board.values())==meta['image_bytes']
        print(mode,'archives checked',flush=True)
        routes=samples(mode)
        assert set(routes)-{'unsupported'}==set(names)
        if reference is None:
            reference=routes
        assert routes==reference
        for k in names:
            board[k].update(samples=len(routes[k]),ids=sorted({f'{r[1]:02X}' for r in routes[k]}))
        def changed(a,b):
            left,right=trees[a],trees[b]
            return sorted(f for f in left.keys()|right.keys() if left.get(f)!=right.get(f))
        pairs=Counter(len(changed(a,b)) for a,b in combinations(names,2))
        assert sum(pairs.values()) == 1596 and 0 not in pairs
        selected={}
        for pair in focus:
            a,b=pair.split()
            l,r=[bytes.fromhex((folder(k,mode)/'inputs/sink-program.hex').read_text()) for k in (a,b)]
            selected[pair]=dict(changes=changed(a,b),sink_byte_diff=sum(i!=j for i,j in zip(l,r))+abs(len(l)-len(r)))
        modes[mode]=dict(archive=meta['sha256'],image_bytes=meta['image_bytes'],pairs=sum(pairs.values()),
                         changed_files=dict(sorted(pairs.items())),focus=selected,
                         distinct_sinks=len({b[mode]['sink'] for b in board.values()}))
        print(mode,'routes and pairs checked',flush=True)
    variants = [k for k in names if board[k]['debug']['image'] != board[k]['release']['image']]
    for pair, details in modes['debug']['focus'].items():
        if not set(pair.split()).intersection(variants):
            assert modes['release']['focus'][pair] == details
    return dict(baseline=1325,scope='Archived FIT for debug. Both ZIPs and ARM selection. No new synthesis or gameplay.',
                accepted=sum(b['samples'] for b in board.values()),unsupported=len(reference.get('unsupported',[])),
                at_lab_limit=sum(b['LAB']==963 for b in board.values()),
                at_m9k_limit=sum(b['M9K']==56 for b in board.values()),
                different_images=variants,
                modes=modes,boards=board)


if __name__=='__main__':
    report=audit()
    (REPORT/'nes-board-audit1326.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print({k:v for k,v in report.items() if k not in ('boards','modes')})
