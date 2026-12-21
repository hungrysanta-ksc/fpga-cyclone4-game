# SPDX-License-Identifier: MIT
"""Audit the installed pair and separate shared transport from mapper-specific changes."""
from collections import Counter, defaultdict
from itertools import combinations
import json

import audit_boards1341 as prior
from audit_boards1318 import PROBES, REPORT, inputs, sha

NEW = {'cdx':1343, 'axd':1344, 'm5r':1345}
RECORDS = {n: json.loads((REPORT/f'nes-boards{n}.json').read_bytes()) for n in NEW.values()}
NAMES = [f[4:-4] for f in RECORDS[1345]['installed_images']]
GROUPS = {
    'latch': 'axd cdx nr0',
    'mmc5-rom': 'ex5 ex5w m5r',
    'mmc5-ram': 'ex5r m5d m5g m5p m5u',
    'vrc': 'v4l v4u m21 vrc2a vrc6 vrc7b',
    'bandai': 'b159u b16e f16',
    'mmc3-extended': '191 192 m12 mx195u sh2u',
    'mmc3': 'chrrom hkrom m4-32 m4b m4eq m4u tb',
    'mmc1': 'chrram ms s1u sxu',
    'other': 'f7u mdu n163 t48u',
}
FOCUS = tuple(' '.join(pair) for g in GROUPS.values() for pair in combinations(g.split(),2)) + (
    'ex5 m5u','ex5w m5u','m5r m5u','ex5r ex5','m4eq 192','m4u mx195u')
TRANSPORT = {'nes_rom_spi.sv','nes_rom_boot.sv','nes_rom_loader.sv','nes_spi_boot.sv','nes_source_epoch207.sv'}
CHECKPOINT = {'nes_checkpoint_memory.sv','nes_checkpoint_spi.sv','rtl/savestates.vhd','rtl/bus_savestates.vhd',
              'rtl/regs_savestates.sv','rtl/statemanager.vhd','nes_chr_snapshot.sv'}
DISPLAY = {'rtl/ppu.sv','sink-program.hex','nes_frame900.sv','nes_display1010.sv',
           'nes_patch_capture181.sv','nes_patch_rows181.sv','nes_obj_capture611.sv','nes_source_tile192.sv'}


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


def classify(name):
    if name in TRANSPORT:return 'loader'
    if name in CHECKPOINT:return 'checkpoint'
    if name in DISPLAY or name.startswith('nes_native_'):return 'display'
    if name.endswith(('.qsf','.sdc')):return 'project'
    return 'other'


def details(report,mode,trees,*,names=NAMES):
    # Exact file equality is a filter for review, never a claim of identical behavior.
    board=report['boards']
    stats=Counter()
    compared=Counter()
    close=[]
    sources=defaultdict(set)
    for tree in trees.values():
        for path,digest in tree.items():sources[path].add(digest)
    for a,b in combinations(names,2):
        x,y=trees[a],trees[b]
        delta=[f for f in x.keys()|y.keys() if x.get(f)!=y.get(f)]
        diff=Counter(map(classify,delta))
        compared[len(delta)]+=1
        if board[a][mode]['sink']!=board[b][mode]['sink']:continue
        if board[a]['spi_words']!=board[b]['spi_words'] or not board[a]['spi_words']:continue
        stats['same_words']+=1
        if diff['checkpoint']:continue
        stats['same_checkpoint']+=1
        if diff['display']:continue
        stats['same_display']+=1
        close.append((len(delta),a,b))
    assert stats['same_words']==report['modes'][mode]['same_sink_and_word_count']
    assert dict(compared)==report['modes'][mode]['changed_files']
    return dict(counts=dict(stats),shortlist=sorted(close),
                checkpoint_files=sorted(CHECKPOINT), display_files=sorted(k for k in sources if classify(k)=='display'),
                versions_per_path={k:len(v) for k,v in sorted(sources.items()) if len(v)>1})


def audit():
    report=prior.audit(baseline=1345,record=RECORDS[1345],count=40,names=NAMES,
                       folder=folder,resource=resource,groups=GROUPS,focus=FOCUS)
    assert report['different_images']==['chrram']
    report['sampled_ids']=len({i for b in report['boards'].values() for i in b['ids']})
    report['stages']=[]
    for pair in ('chrrom m4-32','192 mx195u','v4l v4u','m5g m5p'):
        a,b=pair.split()
        data=report['modes']['debug']['focus'][pair]
        boards=[report['boards'][k] for k in (a,b)]
        report['stages'].append(dict(
            pair=pair,headers=sum(x['samples'] for x in boards),
            differing_files=len(data['changes']),cart_lines=data['cart_lines'],
            words=[x['spi_words'] for x in boards],sink_byte_diff=data['sink_byte_diff'],
            checkpoint_delta=[k for k in data['changes'] if classify(k)=='checkpoint'],
            display_delta=[k for k in data['changes'] if classify(k)=='display']))
    trees={}
    for mode in report['modes']:
        for k in NAMES:
            if mode=='debug' or k in report['different_images']:
                trees[k]=inputs(folder(k,mode))
        report['modes'][mode]['filters']=details(report,mode,trees)
    return report


if __name__=='__main__':
    report=audit()
    (REPORT/'nes-board-audit1346.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print({k:v for k,v in report.items() if k not in ('boards','modes')})
