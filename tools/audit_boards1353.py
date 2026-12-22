# SPDX-License-Identifier: MIT
"""Audit the installed pair and separate shared transport from mapper-specific changes."""
from collections import Counter
from pathlib import Path
import re
from zlib import crc32
from package_exrom1072 import debug_crc
from itertools import combinations
import json

import audit_boards1346 as prior
from audit_boards1341 import audit as inventory
from audit_boards1318 import PROBES, REPORT, inputs, sha

NEW = {'mc3':1347, 'mxr':1348, 'v4r':1350, 'm5w':1352}
RECORDS = {n: json.loads((REPORT/f'nes-boards{n}.json').read_bytes()) for n in NEW.values()}
NAMES = [f[4:-4] for f in RECORDS[1352]['installed_images']]
GROUPS = {
    'latch': 'axd cdx nr0',
    'mmc5-rom': 'ex5 ex5w m5r',
    'mmc5-ram': 'ex5r m5d m5w m5u',
    'vrc': 'v4r m21 vrc2a vrc6 vrc7b',
    'bandai': 'b159u b16e f16',
    'mmc3-extended': '191 mxr m12 sh2u',
    'mmc3': 'mc3 hkrom m4b m4eq m4u tb',
    'mmc1': 'chrram ms s1u sxu',
    'other': 'f7u mdu n163 t48u',
}
FOCUS = tuple(' '.join(pair) for g in GROUPS.values() for pair in combinations(g.split(),2)) + (
    'ex5 m5u','ex5w m5u','m5r m5u','ex5r ex5','m4eq mxr','m4u mxr','m21 mdu','mdu vrc2a')


def folder(k,mode='debug'):
    if k not in NEW:
        return prior.folder(k,mode)
    n=NEW[k]
    return PROBES/f'nes-window{n}'/RECORDS[n]['core_trial']/'fit'


def resource(k):
    if k not in NEW:
        return prior.resource(k)
    fit=RECORDS[NEW[k]]['fit']
    assert sha((folder(k)/'board.rbf').read_bytes())==fit['rbf_sha256']
    return dict(record=f'nes-boards{NEW[k]}', **{f:fit[f] for f in ('LE','LAB','M9K','min_slack_ns')})



def word_counts(k,mode):
    # The raw WORDS parameter alone misses size-dependent save boundaries.
    text=(folder(k,mode)/'inputs/nes_checkpoint_spi.sv').read_text()
    if k=='m5w':
        a,b=re.search(r"state_end=BASE\+\(mw_small \? 26'd(\d+) : 26'd(\d+)\)",text).groups()
        assert all(int(x)%2==0 for x in (a,b))
        return [int(a)//2,int(b)//2]
    n=int(re.search(r'\bWORDS\s*=\s*(\d+)\s*;',text)[1])
    return sorted({n,*map(int,re.findall(r'stream_addr>=BASE\+2\*(\d+)',text))})


def resolution(board):
    # Check old dumps at the actual cold debug programmer boundary. No new
    # policy is installed. These fixtures target two pre-existing redirects.
    cases={0x58b95757:('b16e',0xaa,'f16',0xab),0x2688c123:('b16e',0xaa,'b159u',0xa9),
           0xae9a9c3d:('b16e',0xaa,'b16e',0xaa),0x5de78f74:('f16',0xac,'f16',0xac),
           0xfea7de5c:('b159u',0xa9,'b159u',0xa9),0x6f8906ad:('sxu',0x86,'sxu',0x86)}
    for c in (0xa1489f3e,0xc913299c,0x69ecbeaa):
        cases[c]=('sxu',0x86,'ms',0x8f)
    counts=Counter({k:b['samples'] for k,b in board.items()})
    tested=[]
    arm=PROBES/'nes-window1352'/RECORDS[1352]['arm_trial']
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
            tested.append(dict(crc=f'{c:08x}',initial=start,selected=end,id=f'{final:02X}'))
            print('verified',tested[-1],flush=True)
    assert len(tested)==len(cases) and {int(t['crc'],16) for t in tested}==cases.keys()
    assert sum(counts.values())==114 and min(counts.values())>0
    return dict(cold_debug_checks=tested,header_counts_adjusted_for_verified_cases=dict(counts))


def audit():
    report=inventory(baseline=1352,record=RECORDS[1352],count=36,names=NAMES,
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
        assert filters['same_nes_v']==[('b16e','f16')]
        for k in NAMES:
            report['boards'][k][mode]['save_words']=word_counts(k,mode)
        assert len(filters['shortlist'])==4
        for _,a,b in filters['shortlist']:
            assert report['boards'][a][mode]['save_words']==report['boards'][b][mode]['save_words']
        original=json.loads((REPORT/'nes-board-plan1311.json').read_bytes())['archives'][mode]
        info['saved_since_1310']=original['image_bytes']-info['image_bytes']
        info['saved_since_1345']=prior.RECORDS[1345]['archives'][mode]['image_bytes']-info['image_bytes']
        for key in ('m5w','sxu'):
            assert report['boards'][key][mode]['save_words']==(
                [34529,35553] if key=='m5w' else [5730,6754])
        for pair in ('b16e f16','m21 vrc2a','mc3 m4eq','b159u b16e','b159u f16'):
            row=info['focus'][pair]
            row['changed_by_role']=dict(Counter(map(prior.classify,row['changes'])))
            row['inputs']=len(row['changes'])
            row['existing_bytes']=sum(report['boards'][k][mode]['bytes'] for k in pair.split())
    report['review_order']=['b16e f16','m21 vrc2a','mc3 m4eq','b159u with combined Bandai']
    report['hardware_1352']=['Gaiden opening','Z2 slot 1 command placement','Z2 slot 2 battle display']
    return report


if __name__=='__main__':
    report=audit()
    (REPORT/'nes-board-audit1353.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print({k:v for k,v in report.items() if k not in ('boards','modes','resolution')})
