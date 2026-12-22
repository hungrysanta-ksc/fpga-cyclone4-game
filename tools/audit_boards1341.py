"""Audit the installed NES 1340 pair and compare build inputs for the next merges."""
from collections import Counter, defaultdict
from itertools import combinations
from difflib import unified_diff
import json
from pathlib import Path
import re
from zipfile import ZipFile

from check_boards1317 import Machine, drive, fat16, classify
from audit_boards1318 import PROBES, REPORT, inputs, sha, decode
import audit_boards1326 as old


new = {'au':1328, 's1u':1329, 'v4l':1332, 'f7u':1333, 'ms':1334, 'm4eq':1335,
       'sxu':1336, 'mdu':1337, 'm5u':1338, 'sh2u':1339, 'axu':1340}
records = {n: json.loads((REPORT / f'nes-boards{n}.json').read_bytes()) for n in new.values()}
names = [f[4:-4] for f in records[1340]['installed_images']]


def folder(k, mode='debug'):
    if k not in new:
        return old.folder(k, mode)
    n = new[k]
    return PROBES / f'nes-window{n}' / records[n]['core_trial'] / 'fit'


def resource(k):
    if k not in new:
        return old.resource(k)
    fit=records[new[k]]['fit']
    assert sha((folder(k)/'board.rbf').read_bytes())==fit['rbf_sha256']
    return dict(record=f'nes-boards{new[k]}', **{f:fit[f] for f in ('LE','LAB','M9K','min_slack_ns')})


def samples(mode, *, baseline=1340, record=records[1340], names=names):
    root = PROBES / f"nes-window{baseline}" / record['arm_trial'] / mode / 'link/src'
    assert sha((root / 'obj-nes-100/firmware.stm').read_bytes()) == record['arm'][mode]['sha256']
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
            result[name].append((f.name, ident, len(raw), sha(raw), raw[:16].hex()))
    return result


groups = {
    '01-rom-latches': 'm3 cd11 cn128',
    '02-ram-latches': 'au axu',
    '03-mmc5-rom': 'ex5 ex5s ex5w m5u m5z',
    '04-vrc4': 'v4l v4u m21',
    '05-bandai': 'b159u b16e f16',
    'mmc5-save': 'ex5r m5d m5g m5p',
    'mmc3-extended': '191 192 m12 mx195u sh2u',
    'mmc3-variants': 'chrrom hkrom m4eq m4u tb',
    'mmc1': 'chrram ms s1u sxu',
    'distinct-vrc': 'vrc2a vrc6 vrc7b',
    'distinct': 'f7u mdu n163 t48u',
    'controls': 'nr0 m4b m4-32',
}
focus = ('m3 cd11', 'm3 cn128', 'cd11 cn128', 'au axu', 'ex5s ex5w', 'm5z ex5w',
         'ex5 m5u', 'ex5 ex5w', 'chrrom m4-32', 'm5u m5z', 'ex5s m5z', 'v4l v4u', 'v4l m21', 'm21 vrc2a',
         'b159u b16e', 'b16e f16', 'm5g m5p', '191 192', '192 mx195u',
         '192 sh2u', 'm4eq m4u', 's1u ms', 'sxu chrram', 'v4l vrc7b',
         'hkrom vrc7b', 'm4b m4-32', 'nr0 m3')

def audit(*, baseline=1340, record=records[1340], count=44, names=names, folder=folder,
          resource=resource, groups=groups, focus=focus):
    assert sorted(k for g in groups.values() for k in g.split())==sorted(names)
    assert len(set(names))==count
    board={}
    for k in names:
        words=re.search(r'\bWORDS\s*=\s*(\d+)\s*;',(folder(k)/'inputs/nes_checkpoint_spi.sv').read_text())
        board[k]=dict(**resource(k),spi_words=int(words[1]) if words else None,
                      group=next(g for g,v in groups.items() if k in v.split()))
    modes={}
    decoded={}
    sources={}
    reference=None
    for mode in ('debug', 'release'):
        meta=record['archives'][mode]
        archive=PROBES/f'nes-window{baseline}'/'handoff'/meta['zip']
        assert sha(archive.read_bytes())==meta['sha256']
        trees={}
        with ZipFile(archive) as z:
            manifest=json.loads(z.read('manifest.json'))['files']
            assert sorted(f[8:] for f in z.namelist() if re.fullmatch('sd2snes/nes-.*[.]bi3',f))==sorted(record['installed_images'])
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
                board[k][mode]=dict(image=digest,bytes=len(blob),sink=sha(bytes.fromhex((d/'inputs/sink-program.hex').read_text())))
        assert len({b[mode]['image'] for b in board.values()})==count
        assert sum(b[mode]['bytes'] for b in board.values())==meta['image_bytes']
        print(mode,'archives checked',flush=True)
        routes=samples(mode,baseline=baseline,record=record,names=names)
        assert set(routes)-{'unsupported'}==set(names)
        if reference is None:
            reference=routes
        assert routes==reference
        for k in names:
            board[k].update(samples=len(routes[k]),ids=sorted({f'{r[1]:02X}' for r in routes[k]}))
            board[k]['prg_chr_units'] = sorted({r[4][8:12] for r in routes[k]})
        def changed(a,b):
            left,right=trees[a],trees[b]
            return sorted(f for f in left.keys()|right.keys() if left.get(f)!=right.get(f))
        pairs=Counter(len(changed(a,b)) for a,b in combinations(names,2))
        assert sum(pairs.values()) == count*(count-1)//2 and 0 not in pairs
        matching = [(a,b) for a,b in combinations(names,2) if board[a][mode]['sink']==board[b][mode]['sink']]
        same_count = [(a,b) for a,b in matching if board[a]['spi_words'] is not None
                      and board[a]['spi_words']==board[b]['spi_words']]
        carts = {k: (folder(k,mode)/'inputs/cart_nrom.sv').read_bytes().decode('latin1').splitlines()
                 for k in names}
        # Line differences rank pairs for review only. Include the other RTL and SDC files below.
        def cart_delta(a,b):
            diff = unified_diff(carts[a], carts[b], n=0)
            return sum(line.startswith(('+','-')) for line in list(diff)[2:])
        nearest = sorted((cart_delta(a,b), a, b) for a,b in same_count)
        selected={}
        for pair in focus:
            a,b=pair.split()
            l,r=[bytes.fromhex((folder(k,mode)/'inputs/sink-program.hex').read_text()) for k in (a,b)]
            selected[pair]=dict(changes=changed(a,b),cart_lines=cart_delta(a,b),
                                sink_byte_diff=sum(i!=j for i,j in zip(l,r))+abs(len(l)-len(r)))
        modes[mode]=dict(archive=meta['sha256'],image_bytes=meta['image_bytes'],pairs=sum(pairs.values()),
                         changed_files=dict(sorted(pairs.items())),focus=selected,
                         nearest_cart=nearest[:12], same_sink=len(matching), same_sink_and_word_count=len(same_count),
                         programs=dict(Counter(b[mode]["sink"] for b in board.values())))
        print(mode,'routes and pairs checked',flush=True)
    variants = [k for k in names if board[k]['debug']['image'] != board[k]['release']['image']]
    for pair, details in modes['debug']['focus'].items():
        if not set(pair.split()).intersection(variants):
            assert modes['release']['focus'][pair] == details
    return dict(baseline=baseline,scope='Archived FIT for debug. Both ZIPs and ARM selection. No new synthesis or gameplay.',
                accepted=sum(b['samples'] for b in board.values()),unsupported=len(reference.get('unsupported',[])),
                at_lab_limit=sum(b['LAB']==963 for b in board.values()),
                at_m9k_limit=sum(b['M9K']==56 for b in board.values()),
                at_both_limits=sum(b['LAB']==963 and b['M9K']==56 for b in board.values()),
                flash_free={m:212992-record['arm'][m]['flash'] for m in modes},
                different_images=variants,
                modes=modes,boards=board)


if __name__=='__main__':
    report=audit()
    (REPORT/'nes-board-audit1341.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print({k:v for k,v in report.items() if k not in ('boards','modes')})
