# SPDX-License-Identifier: MIT
"""Compare both 1357 archives and screen candidate pairs against linked ARM geometry."""
from collections import Counter
from pathlib import Path
import re
from zlib import crc32
from package_exrom1072 import debug_crc
from itertools import combinations
import json

import audit_boards1353 as previous
import audit_boards1346 as prior
from audit_boards1341 import audit as inventory
from audit_boards1318 import PROBES, REPORT, inputs, sha

NEW = {'v2u':1355, 'mcu':1356, 'bnd':1357}
RECORDS = {n: json.loads((REPORT/f'nes-boards{n}.json').read_bytes()) for n in NEW.values()}
NAMES = [f[4:-4] for f in RECORDS[1357]['installed_images']]
GROUPS = {
    'latch': 'axd cdx nr0',
    'mmc5-rom': 'ex5 ex5w m5r',
    'mmc5-ram': 'ex5r m5d m5w m5u',
    'vrc': 'v4r v2u vrc6 vrc7b',
    'bandai': 'bnd',
    'mmc3-extended': '191 mxr m12 sh2u',
    'mmc3': 'mcu hkrom m4b m4u tb',
    'mmc1': 'chrram ms s1u sxu',
    'other': 'f7u mdu n163 t48u',
}
FOCUS = tuple(' '.join(pair) for g in GROUPS.values() for pair in combinations(g.split(),2)) + (
    'ex5 m5u','ex5w m5u','m5r m5u','ex5r ex5','mcu mxr','m4u mxr','v2u mdu','m12 mcu','mcu 191','axd chrram','vrc6 mdu')


def folder(k,mode='debug'):
    if k not in NEW:
        return previous.folder(k,mode)
    n=NEW[k]
    return PROBES/f'nes-window{n}'/RECORDS[n]['core_trial']/'fit'


def resource(k):
    if k not in NEW:
        return previous.resource(k)
    fit=RECORDS[NEW[k]]['fit']
    assert sha((folder(k)/'board.rbf').read_bytes())==fit['rbf_sha256']
    return dict(record=f'nes-boards{NEW[k]}', **{f:fit[f] for f in ('LE','LAB','M9K','min_slack_ns')})


ARM=PROBES/'nes-window1357'/RECORDS[1357]['arm_trial']


def resolution(board,*,arm=ARM):
    # Check old dumps at the actual cold debug programmer boundary. No new
    # policy is installed. Include both same-image and cross-image redirects.
    cases={0x58b95757:('bnd',0xaa,'bnd',0xab),0x2688c123:('bnd',0xaa,'bnd',0xa9),
           0xae9a9c3d:('bnd',0xaa,'bnd',0xaa),0x5de78f74:('bnd',0xac,'bnd',0xac),
           0xfea7de5c:('bnd',0xa9,'bnd',0xa9),0x6f8906ad:('sxu',0x86,'sxu',0x86)}
    for c in (0xa1489f3e,0xc913299c,0x69ecbeaa):
        cases[c]=('sxu',0x86,'ms',0x8f)
    counts=Counter({k:b['samples'] for k,b in board.items()})
    tested=[]
    for directory in ('test','nes2','nes3','nes4','nes5','nes6','fixed1'):
        for path in sorted((Path.home()/'Downloads'/directory).glob('*.nes')):
            data=path.read_bytes()
            c=crc32(data)
            if c not in cases:continue
            start,ident,end,final=cases[c]
            dest=f'/sd2snes/nes-{end}.bi3'.encode()
            assert debug_crc(data,arm,ident,reentry=False,resolved=final,
                             image=dest,initial_image=f'/sd2snes/nes-{start}.bi3'.encode())==dest
            counts[start]-=1
            counts[end]+=1
            tested.append(dict(crc=f'{c:08x}',initial=start,initial_id=f'{ident:02X}',selected=end,id=f'{final:02X}'))
            print('verified',tested[-1],flush=True)
    assert len(tested)==len(cases) and {int(t['crc'],16) for t in tested}==cases.keys()
    assert sum(counts.values())==114 and min(counts.values())>0
    return dict(cold_debug_checks=tested,header_counts_adjusted_for_verified_cases=dict(counts))


def component(k,mode,*,folder=folder):
    """Summarize actual widths and, if retained, inclusive fitted entities."""
    f=folder(k,mode)
    def width(file,signal):
        text=(f/'inputs'/file).read_text()
        match=re.search(r'\[(\d+):0\]\s+'+signal+r'\b',text)
        return int(match[1])+1 if match else None
    fit=f/'board.fit.rpt'
    entities={}
    if fit.is_file():
        for line in fit.read_text('latin1').splitlines():
            if not line.startswith(';'):continue
            fields=line.split(';')
            entity=fields[1].strip().split(':')[0].lstrip('|')
            if entity in ('cart_top','nes_native_compact181','nes_native_raster181','nes_rom_boot'):
                assert entity not in entities
                entities[entity]=int(fields[2].strip().split()[0].replace(',',''))
    return dict(obj_tracking_bits=width('nes_native_compact181.sv','rank_valid'),
                loader_count_bits=width('nes_rom_loader.sv','loaded_bytes'),
                inclusive_entity_le=entities or None)


def linked_arguments(mode,*,arm=ARM,names=NAMES):
    """Read geometry at first menu choice only. Not a claim of a completed SPI transfer."""
    from check_boards1317 import Machine,drive,classify,fat16
    root=arm/mode/'link/src'
    base=Machine(root,fat16())
    result=Counter()
    for directory in ('test','nes2','nes3','nes4','nes5','nes6','fixed1'):
        for file in sorted((Path.home()/'Downloads'/directory).glob('*.nes')):
            raw=file.read_bytes()
            ident=classify(base,raw[:16],len(raw)) if len(raw)>=16 else None
            if not ident:continue
            m=Machine(root,drive(raw))
            m.u.mem_map(0xe000e000,4096)
            m.u.mem_write(m.sym['file_lfn'],b'0:/test.nes\0')
            fn,=[f for f in m.sym if f.startswith('nes_menu_select_rom')]
            assert m.call(fn,m.sym['file_lfn'])==1
            route=bytes(m.u.mem_read(m.sym['nes_board_file'],32)).split(b'\0')[0].decode()
            k=route.split('nes-')[-1][:-4]
            assert k in names and m.u.mem_read(m.sym['nes_board_id'],1)[0]==ident
            geom=m.call('nes_begin_geometry')
            assert geom<256 and not (geom&3)
            result[(k,f'{ident:02X}',raw[4:6].hex(),geom)]+=1
    return [dict(image=k,id=i,prg_chr_units=u,geometry=g,count=n)
            for (k,i,u,g),n in sorted(result.items())]


def screening(report,mode,trees,*,arm=ARM,names=NAMES,folder=folder):
    block=report['modes'][mode]
    cards=report['boards']
    block['components']={k:component(k,mode,folder=folder) for k in names}
    args=block['menu_geometry']=linked_arguments(mode,arm=arm,names=names)
    assert sum(a['count'] for a in args)==report['accepted']
    stages=Counter()
    for a,b in combinations(names,2):
        if cards[a][mode]['sink']!=cards[b][mode]['sink']:continue
        stages['program']+=1
        if cards[a][mode]['save_words']!=cards[b][mode]['save_words']:continue
        stages['save_lengths']+=1
        diff=[f for f in trees[a].keys()|trees[b].keys() if trees[a].get(f)!=trees[b].get(f)]
        if any(prior.classify(f)=='checkpoint' for f in diff):continue
        stages['checkpoint']+=1
        if any(prior.classify(f)=='display' for f in diff):continue
        stages['display']+=1
        if 'rtl/nes.v' not in diff:stages['core']+=1
    block['exact_stages']={s:stages[s] for s in ('program','save_lengths','checkpoint','display','core')}
    review=[]
    for pair,row in block['focus'].items():
        left,right=pair.split()
        x,y=[{v['geometry'] for v in args if v['image']==k} for k in (left,right)]
        row['shared_menu_geometry']=sorted(x&y)
        row['same_save_lengths']=cards[left][mode]['save_words']==cards[right][mode]['save_words']
        row['changed_display']=[n for n in row['changes'] if prior.classify(n)=='display']
        # Unlike exact_stages, allow display changes. Exclude unrelated families,
        # configuration collisions and width changes from the first review.
        c=block['components']
        if (cards[left]['group']==cards[right]['group'] and cards[left]['group']!='other'
            and row['same_save_lengths'] and not row['sink_byte_diff']
            and not row['changed_by_role'].get('checkpoint') and not x&y
            and all(c[left][k] and c[left][k]==c[right][k]
                    for k in ('obj_tracking_bits','loader_count_bits'))):
            review.append(pair)
    block['review_candidates']=sorted(review)


def audit():
    report=inventory(baseline=1357,record=RECORDS[1357],count=32,names=NAMES,
                     folder=folder,resource=resource,groups=GROUPS,focus=FOCUS)
    assert report['different_images']==['chrram']
    report['sampled_ids']=len({i for b in report['boards'].values() for i in b['ids']})
    report['resolution']=resolution(report['boards'])
    trees={}
    for mode in report['modes']:
        for k in NAMES:
            if mode=='debug' or k in report['different_images']:
                trees[k]=inputs(folder(k,mode))
        info=report['modes'][mode]
        filters=info['filters']=prior.details(report,mode,trees,names=NAMES)
        filters['same_nes_v']=[(a,b) for _,a,b in filters['shortlist']
                               if trees[a]['rtl/nes.v']==trees[b]['rtl/nes.v']]
        for k in NAMES:
            report['boards'][k][mode]['save_words']=previous.word_counts(k,mode) if k not in NEW else [report['boards'][k]['spi_words']]
        original=json.loads((REPORT/'nes-board-plan1311.json').read_bytes())['archives'][mode]
        info['saved_since_1310']=original['image_bytes']-info['image_bytes']
        info['saved_since_1352']=previous.RECORDS[1352]['archives'][mode]['image_bytes']-info['image_bytes']
        for key in ('m5w','sxu'):
            assert report['boards'][key][mode]['save_words']==(
                [34529,35553] if key=='m5w' else [5730,6754])
        for pair,row in info['focus'].items():
            row['changed_by_role']=dict(Counter(map(prior.classify,row['changes'])))
            row['inputs']=len(row['changes'])
            row['existing_bytes']=sum(report['boards'][k][mode]['bytes'] for k in pair.split())
        screening(report,mode,trees)
    assert report['modes']['debug']['menu_geometry']==report['modes']['release']['menu_geometry']
    order=['ex5w m5r','mcu hkrom','v4r vrc7b']
    assert all(m['review_candidates']==sorted(order) for m in report['modes'].values())
    report['review_order']=order
    report['hardware_1357']='User confirmed play and quick save/load for all five games'
    return report


if __name__=='__main__':
    report=audit()
    (REPORT/'nes-board-audit1358.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print({k:v for k,v in report.items() if k not in ('boards','modes','resolution')})
