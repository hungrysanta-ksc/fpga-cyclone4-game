# SPDX-License-Identifier: MIT
"""Reconcile the 1362 ZIPs, paired ARM links, archived fits and pairwise source barriers."""
from collections import Counter
from itertools import combinations
import json
import audit_boards1358 as last
from audit_boards1318 import PROBES, REPORT, inputs, sha
from audit_boards1341 import audit as inventory
from audit_boards1346 import classify, details
from audit_boards1353 import word_counts

NEW={'x5u':1360,'m36':1361,'v47':1362}
RECORDS={n:json.loads((REPORT/f'nes-boards{n}.json').read_bytes()) for n in NEW.values()}
BASE=RECORDS[1362]
ARM=PROBES/'nes-window1362'/BASE['arm_trial']
NAMES=[fn[4:-4] for fn in BASE['installed_images']]
GROUPS={**last.GROUPS,'mmc5-rom':'ex5 x5u','mmc3':'m36 m4b m4u tb','vrc':'v2u v47 vrc6'}
FOCUS=tuple(' '.join(pair) for group in GROUPS.values() for pair in combinations(group.split(),2))+(
    'ex5 m5u','x5u m5u','ex5r ex5','m36 mxr','m4u mxr','v2u mdu','m12 m36','m36 191','axd chrram','vrc6 mdu',
    'cdx s1u','cdx t48u','bnd t48u','m36 t48u','axd bnd','ms f7u','m4u nr0')

def folder(k,mode='debug'):
    if k not in NEW:
        return last.folder(k,mode)
    n=NEW[k]
    rec=RECORDS[n]
    return PROBES/f'nes-window{n}'/(rec['trial'] if n==1360 else rec['core_trial'])/'fit'

def resource(k):
    if k not in NEW:
        return last.resource(k)
    fit=RECORDS[NEW[k]]['fit']
    assert sha((folder(k)/'board.rbf').read_bytes())==fit['rbf_sha256']
    return dict(record=f'nes-boards{NEW[k]}', **{f:fit[f] for f in ('LE','LAB','M9K','min_slack_ns')})

def pair_checks(report,mode,trees):
    cards=report['boards']
    m=report['modes'][mode]
    geom={k:{d['geometry'] for d in m['menu_geometry'] if d['image']==k} for k in NAMES}
    c=m['components']
    assert all(geom.values())
    pairs={}
    for l,r in combinations(NAMES,2):
        a,b=cards[l],cards[r]
        if a[mode]['sink']!=b[mode]['sink'] or a[mode]['save_words']!=b[mode]['save_words']:
            continue
        diff=sorted(p for p in trees[l].keys()|trees[r].keys() if trees[l].get(p)!=trees[r].get(p))
        counts=Counter(map(classify,diff))
        blocks=[]
        if counts['checkpoint']:blocks.append('checkpoint')
        if geom[l]&geom[r]:blocks.append('begin')
        for field in ('obj_tracking_bits','loader_count_bits'):
            if not c[l][field] or c[l][field]!=c[r][field]:blocks.append(field)
        if a['group']!=b['group'] or a['group']=='other':blocks.append('family')
        pairs[f'{l} {r}']=dict(barriers=blocks,overlap=sorted(geom[l]&geom[r]),changes=dict(counts),
                               same_core='rtl/nes.v' not in diff)
    assert len(pairs)==m['exact_stages']['save_lengths']
    assert sorted(k for k,v in pairs.items() if not v['barriers'])==m['review_candidates']
    m['same_program_and_lengths']=pairs
    m['families_only']=[k for k,v in pairs.items() if v['barriers']==['family']]
    m['one_barrier']=[k for k,v in pairs.items() if len(v['barriers'])==1 and 'family' not in v['barriers']]
    m['program_groups']=sorted(sorted(k for k in NAMES if cards[k][mode]['sink']==digest)
                               for digest in {cards[k][mode]['sink'] for k in NAMES})

def admission(report):
    """Reconstruct accepted byte sets from the simulator output and bind source hashes."""
    root=PROBES/'nes-window1363'
    import re
    sweep=json.loads((root/'begin.json').read_bytes())
    log=(root/'begin-vsim.log').read_text(errors='replace')
    assert '# Errors: 0,' in log and '# PASS BEGIN sweep' in log
    samples=re.findall(r'# ARG (\d+) ([0-9a-fA-F]+)',log)
    assert [int(i) for i,_ in samples]==list(range(256))
    assert list(sweep)==NAMES+['chrram_release']
    for i,k in enumerate(sweep):
        assert sweep[k]['arguments']==[int(j) for j,value in samples if int(value,16)&(1<<i)]
    for mode,m in report['modes'].items():
        flags=2 if mode=='debug' else 3
        def module(k):
            return sweep['chrram_release' if (mode=='release' and k=='chrram') else k]
        domains={}
        for k in NAMES:
            src=folder(k,mode)/'inputs/nes_rom_spi.sv'
            assert sha(src.read_bytes())==module(k)['sha256']
            domains[k]={v-flags for v in module(k)['arguments'] if v&3==flags}
            assert domains[k]
        for row in m['menu_geometry']:
            assert row['geometry'] in domains[row['image']]
        hidden=[]
        safe=[]
        pairs=m['same_program_and_lengths']
        for label,row in pairs.items():
            a,b=label.split()
            overlap=domains[a]&domains[b]
            row['loader_overlap']=sorted(overlap)
            assert set(row['overlap'])<=overlap
            if overlap and not row['overlap']:hidden.append(label)
            if not overlap and set(row['barriers'])<=set(['family']):safe.append(label)
        m['unobserved_collisions']=hidden
        m['compatible_interfaces']=safe
        m['disjoint_program_length_pairs']=sum(not r['loader_overlap'] for r in pairs.values())
        assert safe==['cdx s1u','m4u nr0']
        assert hidden==['bnd t48u','cdx nr0','cdx t48u']
        assert not m['review_candidates']
    report['cold_begin']=dict(sources=sweep,transactions=len(sweep)*len(samples),
                              scope='After reset. Single valid command 60 with each argument. No payload.')
    log=(root/'route-vsim.log').read_text(errors='replace')
    assert '# Errors: 0,' in log
    counts=list(map(int,re.findall(r'# PASS paired offsets=(\d+)',log)))
    assert counts==[262144,163840]
    report['address_probe']=dict(old_loaders=['cdx','s1u'],offsets=counts,
        source_sha256={k:sha((folder(k)/'inputs/nes_rom_loader.sv').read_bytes()) for k in ('cdx','s1u')},
        scope='Forced RECEIVE and counter, cdx with cd=1. Logical address, output address, chip and lane only. Excludes length enforcement, bus timing and write enables.')

def audit():
    report=inventory(baseline=1362,record=BASE,count=29,names=NAMES,folder=folder,
                     resource=resource,groups=GROUPS,focus=FOCUS)
    assert report['different_images']==['chrram']
    cards=report['boards']
    report['sampled_ids']=len({i for b in cards.values() for i in b['ids']})
    report['resolution']=last.resolution(cards,arm=ARM)
    original=json.loads((REPORT/'nes-board-plan1311.json').read_bytes())['archives']
    for mode,m in report['modes'].items():
        trees={k:inputs(folder(k,mode)) for k in NAMES}
        m['filters']=details(report,mode,trees,names=NAMES)
        m['saved_since_1310']=original[mode]['image_bytes']-m['image_bytes']
        m['saved_since_1357']=last.RECORDS[1357]['archives'][mode]['image_bytes']-m['image_bytes']
        for k in NAMES:
            lengths=word_counts(k,mode) if k not in NEW and k not in last.NEW else [cards[k]['spi_words']]
            assert all(lengths)
            cards[k][mode]['save_words']=lengths
        for row in m['focus'].values():
            row['changed_by_role']=dict(Counter(map(classify,row['changes'])))
        last.screening(report,mode,trees,arm=ARM,names=NAMES,folder=folder)
        pair_checks(report,mode,trees)
        print(mode,m['exact_stages'],m['review_candidates'],m['one_barrier'],m['families_only'],flush=True)
    a,b=report['modes']['debug'],report['modes']['release']
    for field in ('menu_geometry','program_groups','review_candidates','one_barrier','families_only'):
        assert a[field]==b[field]
    admission(report)
    report['hardware_1362']='User confirmed play and quick save/load on all six games'
    report['scope']='1362 ZIPs, ARM selection, archived FIT, standalone loader simulations. No new merged image or FPS measurement.'
    return report

if __name__=='__main__':
    report=audit()
    (REPORT/'nes-board-audit1363.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print({k:v for k,v in report.items() if k not in ('boards','modes','resolution')})
