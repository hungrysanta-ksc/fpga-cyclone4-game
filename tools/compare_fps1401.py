# SPDX-License-Identifier: MIT
"""Compare timed input paths using the same ARM output schedule and source phases."""
import json
from statistics import mean
from prepare_fps1401 import OUT,BASE

POLICIES={'small':(56,0),'smallpace':(96,0),'smallfrontgap':(56,29),'smallfrontpacegap':(96,29)}
GROUPS={
    'middle':'1825/15000 1827/12000 1862/27500 2110/26000 2319/37320'.split(),
    'middle_edge':'1862/28400 1862/28900 1862/29400 1862/29900 1862/30400 1862/30900 1862/31400 2110/27000 2110/27500 2110/28000 2110/28500 2110/29000 2110/29500 2110/30000 2110/26250 2110/26500 2110/26750 1862/28150 1862/28650 1862/29150 1862/29650'.split(),
    'late':'3320/19000 3338/7000 3338/20000 3320/7000'.split(),
    'late_edge':[f'{k}/{t}' for k in (3320,3338) for t in range(24000,30001,1000)],
    **{f'change_{k}':[f'{k}/{t}' for t in (20000,23000,26000)]
       for k in (3043,3047,3049)}
}

def snapshot(name,key):
    def path(stage,fn):
        file=OUT/stage/name/key/fn
        fw=OUT/name/key.split('-')[-1]/'link/src/obj-nes-100/firmware.stm'
        assert file.stat().st_mtime>=fw.stat().st_mtime
        return json.loads(file.read_bytes())
    r=path('timing','row.json')
    f=path('credit','result.json')
    p=r['input']
    return dict(identity=[r['payloads'],r['tile_order'],r['wire'],p['blocks'],p['d1_bytes']],
                before=p['d0_before_d1'],between=p['d0_between'],first_us=p['first_d1_after_offer_us'],
                receive_us=p['d1_to_confirm_us'],confirmation_us=p['last_confirm_after_ack_us'],
                last_d2_us=r['d2'],seal_us=r['seal'],seal_head=f['seal_head'],preseal=f['preseal'],
                fixed_map_service_ms=sum(r['service'].get('2.2',[])),
                fixed_combined_service_ms=sum(r['service'].get('9.4',[])),
                tile_bytes=r.get('tile_bytes',0),
                residual_bytes=sum(d[4] for d in f['dma'] if d[0]>=f['seal_head']),
                residual_dma_ms=sum(d[1]-d[0] for d in f['dma'] if d[0]>=f['seal_head']),
                seal_to_ack_ms=f['ack_interval_ms']-f['seal_head'],
                fixed_ms=r['consumer']['ack_interval_ms'],ack_ms=f['ack_interval_ms'],line=f['line'],vb=f['vb'])

def roll(data):
    avg={k:round(mean(q[k] for q in data),4) for k in data[0] if k!='identity'}
    return dict(n=len(data),mean=avg,long=sum(q['ack_ms']>45 for q in data),
                fixed_long=sum(q['fixed_ms']>45 for q in data),
                late=sum(q['line']>246 for q in data),vb=sum(q['vb'] for q in data))

def group(keys,names):
    cases=[k.replace('/','-')+'-'+m for k in keys for m in ('debug','release')]
    out={}
    for name in names:
        rows={k:snapshot(name,k) for k in cases}
        base=out['small']['cases'] if out else rows
        for k,v in rows.items():
            assert v['identity']==base[k]['identity'],(name,k)
        out[name]=dict(cases=rows,overall=roll(list(rows.values())),
            recovered=[k for k,x in rows.items() if x['ack_ms']<=45<base[k]['ack_ms']],
            regressed=[k for k,x in rows.items() if x['ack_ms']>45>=base[k]['ack_ms']],
            **{m:roll([q for k,q in rows.items() if k.endswith(m)]) for m in ('debug','release')})
    return out

def compare(arm):
    # Prove that changing the build label and compacting diagnostics did
    # not alter the reference timing on any archived matching sample.
    matched=0
    for section in ('middle','middle_edge','late'):
        before=OUT.parent/('nes-window1400' if section=='middle_edge' else 'nes-window1399')
        for key in GROUPS[section]:
            for mode in ('debug','release'):
                k=key.replace('/','-')+'-'+mode
                for stage,fn,fields in (('timing','row.json',('tile_order','payloads','wire','input','seal','first','d2')),
                                        ('credit','result.json',('vb','line','ack_interval_ms'))):
                    a,b=[json.loads((p/stage/n/k/fn).read_bytes()) for p,n in ((before,'base'),(OUT,'small'))]
                    assert all(a[f]==b[f] for f in fields), (section,k,stage)
                matched+=1
    results={k:group(v,POLICIES) for k,v in GROUPS.items()}
    results['archive_matches']=matched
    for section in ('middle_edge','late_edge'):
        for mode in ('debug','release'):
            x=results[section]
            print(section,mode,[(n,r[mode]['long'],r[mode]['late'],r[mode]['mean']['ack_ms']) for n,r in x.items()])
    results['policies_us']=POLICIES
    for name in POLICIES:
        for mode in ('debug','release'):
            src=OUT/name/mode/'link/src'
            old=BASE/mode/'link/src'
            for file in ('nes_native_sink165.c','nes_plan_service200.c'):
                assert (src/file).read_bytes()==(old/file).read_bytes()
    for section in ('middle_edge','late_edge'):
        assert results[section][arm]['overall']['long']<results[section]['small']['overall']['long']
    assert matched==60
    return results
