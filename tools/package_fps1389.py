# SPDX-License-Identifier: MIT
"""Gate the common ARM update and recheck the existing 27-image set."""
from prepare_fps1389 import OUT,BASE,LAST,RTL,REPO,sys
from package_fps1388 import check_board,load,finish,json
from capture_fps1389 import state
from statistics import mean
from collections import Counter

schedule={1862:(19000,26000,27000,27500,28000),2110:(19000,25000,25500,26000,26500,27000),
          2319:(37320,41000),3320:(19000,),3338:(7000,58000)}
def scene():
    events=load(OUT.parent/'nes-window1387/capture/writes.json')
    report={}
    for a,b in ((1827,1831),(2315,2319)):
        left,right=[state('u'+str(i))[784:4880] for i in (a,b)]
        writes=[w for w in events if a<=w[0]<b]
        assert sorted(w[1] for w in writes)==list(range(4096))
        changed=[i for i in range(4096) if left[i]!=right[i]]
        report[b]=dict(changed_bytes=len(changed),tiles=len({i>>4 for i in changed}),
                       writes_by_frame=Counter(w[0] for w in writes),mask=sorted({w[4] for w in writes}))
        for _,addr,value,*_ in writes:left[addr]=value
        assert left==right
    for key in ('u2313','u2315','u2319'):
        pins=(OUT/'bus/wide1'/(key+'-pins.txt')).read_bytes()
        counts=Counter(int(v,16) for _,_,y,x,v in map(bytes.split,pins.splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        assert sum(counts.values())==57344
        report[key]=dict(colours=len(counts),black=counts[15])
    return report

def package(arm):
    previous=load(REPO/'analysis/nes-fps1388.json')
    hw=load(REPO/'analysis/nes-hardware1388.json')
    r=dict(edition=1389,archives={},hardware1388=hw['hardware1388'],hardware1389=None,
           physical_baseline=hw['focus']['1388'],build=dict(arm=arm.name,board='1388/fit02',baseline=1388),
           scope='Shared ARM, unchanged board. Three-generation traces, simulated DWT at CPI2, fixed ACK and block phases, Mesen 65816. No hardware FPS prediction.',
           verified=load(RTL/'verified.json'),transition=scene())
    check_board(RTL,r)
    for k in ('windows','focus','checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','equal','samples','scene','poison'):
        r[k]=load(arm/(k+'.json'))
    for key,ref,count in (('scene','prior',2),('samples','previous',5)):
        assert len(r[key])==count
        for name,case in r[key].items():
            assert case['debug']==case['release']
            assert case['debug']['screen']==case[ref]['screen']
            assert case['debug']['reconstructed_mismatches']==(41 if name=='u2940' else 0)
    for name,case in r['cross'].items():
        if name!='scroll':
            for mode in ('debug','release'):assert case[mode]['plan']==case['before']['plan']
    for k in ('windows','poison'):
        for row in r[k].values():
            assert row['debug']==row['release']
            assert [v['digest'] for v in row['debug']]==[v['digest'] for v in row['base' if k=='windows' else 'baseline']]
    rows=r['pairs']={}
    late=r['late_lines']={}
    totals=r['timing']={}
    for end,offers in schedule.items():
        batch=[]
        for offer in offers:
            for mode in ('debug','release'):
                label=f'{end}-{offer}-{mode}'
                row=rows[label]=load(arm/(label+'.json'))
                batch.append(row)
                a,b=row['before'],row['after']
                assert a['tile_order']==b['tile_order'] and a['blocks']==b['blocks']
                for v in (a,b):
                    c=v['consumer']
                    v['longest_post_dma_gap_ms']=round(max(y[0]-x[1] for x,y in zip(c['dma'],c['dma'][1:]) if x[0]>=c['seal_head']),4)
                if b['consumer']['line']>246:late[label]=b['consumer']['line']
                assert b['consumer']['vb']<=a['consumer']['vb']
                if end==3338:assert b['consumer']['vb']==(1 if offer==7000 else 4)
        totals[end]={}
        for k in ('before','after'):
            m=lambda f:round(mean(f(v[k]) for v in batch),5)
            totals[end][k]=dict(d0=m(lambda x:x['input']['d0_before_d1']),offer_to_d1_us=m(lambda x:x['input']['first_d1_after_offer_us']),
                d1_confirm_us=m(lambda x:x['input']['d1_to_confirm_us']),ack_ms=m(lambda x:x['consumer']['ack_interval_ms']))
    assert late=={'1862-27500-debug':250,'1862-27500-release':252},late
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1389.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,RTL,out,guide,previous,OUT.parent/'nes-window1380',LAST)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1389.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1])
