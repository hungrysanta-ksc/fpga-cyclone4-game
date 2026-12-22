# SPDX-License-Identifier: MIT
"""Reconcile both installed 1365 sets with their actual loaders and retained board inputs."""
from collections import Counter
from itertools import combinations
from unittest.mock import patch
import json,re
import audit_boards1363 as prev
from audit_boards1363 import PROBES, REPORT, inputs, sha, inventory, classify, details, last

NEW={'cs1':1364,'mn4':1365}
RECORDS={n:json.loads((REPORT/f'nes-boards{n}.json').read_bytes()) for n in NEW.values()}
BASE=RECORDS[1365]
ARM=PROBES/'nes-window1365'/BASE['arm_trial']
NAMES=[fn[4:-4] for fn in BASE['installed_images']]
GROUPS={**prev.GROUPS,'latch':'axd cs1','mmc1':'chrram ms sxu','mmc3':'m36 m4b mn4 tb'}
FOCUS=tuple(' '.join(pair) for group in GROUPS.values() for pair in combinations(sorted(group.split()),2))

def folder(k,mode='debug'):
    if k not in NEW:return prev.folder(k,mode)
    n=NEW[k]
    return PROBES/f'nes-window{n}'/RECORDS[n]['core_trial']/'fit'

def resource(k):
    if k not in NEW:return prev.resource(k)
    fit=RECORDS[NEW[k]]['fit']
    assert sha((folder(k)/'board.rbf').read_bytes())==fit['rbf_sha256']
    return dict(record=f'nes-boards{NEW[k]}', **{f:fit[f] for f in ('LE','LAB','M9K','min_slack_ns')})

def verified(root):
    sweep=json.loads((root/'begin.json').read_bytes())
    log=(root/'begin-vsim.log').read_text(errors='replace')
    assert '# Errors: 0,' in log and '# PASS BEGIN sweep' in log
    samples=re.findall(r'# ARG (\d+) ([0-9a-fA-F]+)',log)
    assert [int(i) for i,_ in samples]==list(range(256))
    for i,(k,row) in enumerate(sweep.items()):
        assert row['arguments']==[int(j) for j,value in samples if int(value,16)&(1<<i)],k
    return sweep

def loaders():
    bank=verified(PROBES/'nes-window1363')
    for k in NEW:
        patchset=verified(folder(k).parent)
        prior=[x for x in patchset if x!=k]
        assert len(prior)==2 and all(bank[x]==patchset[x] for x in prior)
        for x in prior:del bank[x]
        bank[k]=patchset[k]
    assert set(bank)==set(NAMES)|{'chrram_release'}
    return bank

def filters(r,mode,trees,bank):
    m=r['modes'][mode]
    c=r['boards']
    m['filters']=details(r,mode,trees,names=NAMES)
    for row in m['focus'].values():
        row['changed_by_role']=dict(Counter(map(classify,row['changes'])))
    old=json.loads((REPORT/'nes-board-audit1363.json').read_bytes())['boards']
    for k in NAMES:
        if k in NEW:
            words=[c[k]['spi_words']]
            assert words==[2658]
        else:
            assert c[k][mode]['image']==old[k][mode]['image']
            words=old[k][mode]['save_words']
        c[k][mode]['save_words']=words
    last.screening(r,mode,trees,arm=ARM,names=NAMES,folder=folder)
    with patch.object(prev,'NAMES',NAMES):
        prev.pair_checks(r,mode,trees)
    domains={}
    flags=2 if mode=='debug' else 3
    for k in NAMES:
        raw=bank['chrram_release' if mode=='release' and k=='chrram' else k]
        assert sha((folder(k,mode)/'inputs/nes_rom_spi.sv').read_bytes())==raw['sha256']
        domains[k]={v-flags for v in raw['arguments'] if v&3==flags}
        assert domains[k]
    assert all(row['geometry'] in domains[row['image']] for row in m['menu_geometry'])
    same=m['same_program_and_lengths']
    for label,row in same.items():
        a,b=label.split()
        row['loader_overlap']=sorted(domains[a]&domains[b])
        assert set(row['overlap'])<=set(row['loader_overlap'])
    m['interface_counts']=dict(total=len(NAMES)*(len(NAMES)-1)//2,
        same_sink=m['exact_stages']['program'],same_words=len(same),
        same_checkpoint=sum('checkpoint' not in row['barriers'] for row in same.values()),
        disjoint_after_checkpoint=sum('checkpoint' not in row['barriers'] and not row['loader_overlap'] for row in same.values()))
    m['compatible_interfaces']=[k for k,row in same.items() if not row['loader_overlap'] and set(row['barriers'])<={'family'}]
    m['unobserved_collisions']=[k for k,row in same.items() if not row['overlap'] and row['loader_overlap']]
    print(mode,m['interface_counts'],m['exact_stages'],m['compatible_interfaces'],m['one_barrier'],flush=True)

def audit():
    bank=loaders()
    r=inventory(baseline=1365,record=BASE,count=27,names=NAMES,folder=folder,resource=resource,groups=GROUPS,focus=FOCUS)
    r['cold_begin']=bank
    r['resolution']=last.resolution(r['boards'],arm=ARM)
    original=json.loads((REPORT/'nes-board-plan1311.json').read_bytes())['archives']
    for mode,m in r['modes'].items():
        trees={k:inputs(folder(k,mode)) for k in NAMES}
        m['saved_since_1310']=original[mode]['image_bytes']-m['image_bytes']
        filters(r,mode,trees,bank)
    for key in ('menu_geometry','program_groups','interface_counts','compatible_interfaces','one_barrier'):
        assert r['modes']['debug'][key]==r['modes']['release'][key]
    r['hardware_1365']='User confirmed launch and quick save/load for six games. Separate 3 x 60 s Galaga logs.'
    r['scope']='Installed 1365 links and archives. Reuses 1363-65 cold BEGIN sweeps by RTL hash. Counts are screening criteria, not a placement proof.'
    return r

if __name__=='__main__':
    report=audit()
    (REPORT/'nes-board-audit1366.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
