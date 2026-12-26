# SPDX-License-Identifier: MIT
"""Compare actual ARM links and the two queue models. Package only the verified link."""
from arm_fps1384 import OUT,LAST,BASE,RTL,NAME,REPO,sys
from package_fps1381 import finish,sha,statistics,json

def load(path):
    return json.loads(path.read_bytes())

def package(trial):
    arm=OUT/trial
    previous=load(REPO/'analysis/nes-fps1383.json')
    hw=load(REPO/'analysis/nes-hardware1383.json')
    r=dict(edition=1384,archives={},hardware1383=hw['hardware1383'],hardware1384=None,
           build=dict(arm=trial,board='1379/'+RTL.name,baseline=1382),
           scope='D1 replay, ARM firmware, modeled SPI and Mesen 65816. Queue service sensitivity separate. No physical FPS claim.')
    for k in ('checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','equal','samples','scene'):
        r[k]=load(arm/(k+'.json'))
    for key,ref,count in (('scene','prior',2),('samples','previous',5)):
        assert len(r[key])==count
        for name,case in r[key].items():
            assert case['debug']==case['release']
            assert case['debug']['screen']==case[ref]['screen']
            assert case['debug']['reconstructed_mismatches']==(41 if name=='u2940' else 0)
    r['verified']=load(RTL/'verified.json')
    assert r['verified']==previous['verified']
    assert r['verified']['image_sha256']==sha((RTL/NAME).read_bytes())
    for case in r['banks'].values():
        for a,b,c in zip(case['before'],case['after'],case['full'],strict=True):
            assert a['visible']==b['visible']==c['visible']
    from results_fps1384 import display,equality,collect,pin,averages
    from hardware_fps1384 import windows,Path
    # Baseline release differs from the archived firmware only in its wrapper.
    rel=Path('release/link/src/obj-nes-100/firmware.stm')
    old=(BASE/rel).read_bytes()
    replay=(OUT/'base'/rel).read_bytes()
    assert old[:4]+old[8:]==replay[:4]+replay[8:]
    r['hardware_windows']={str(e):windows(Path(sys.argv[2]),e) for e in (1382,1383)}
    names='base,early,long,drain,early_long,drain_long,early_drain,early_drain_long,idle_early,idle'.split(',')
    assert trial in names
    r['d1']={str(k):{key:[len(blocks),sum(len(raw)//2 for _,raw in blocks)] for key,blocks in load(OUT/f'wire{k}/d1.json').items()} for k in pin.groups}
    r['expanded']=equality(trial)
    r['timing']={}
    for n in names:
        row=r['timing'][n]={}
        for mode in ('debug','release'):
            fw=(OUT/n/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
            assert len(fw)<=212992
            row[mode]=dict(bytes=len(fw),sha256=sha(fw))
            if n==trial:assert row[mode]['sha256']==r['checks'][mode]['sha256']
    groups={'46.29':[2779],'47.86':[2873]}
    r['regular']=display(names,groups)
    r['feedback']=display(names,groups,True)
    r['paired']={}
    for n in names:
        r['paired'][n]={}
        for label,ends in groups.items():
            points={}
            for k,v in r['feedback'][n][label]['points'].items():
                pair=OUT/'pair'/n/(k+'.json')
                assert pair.stat().st_mtime>=(OUT/n/k.split('-')[0]/'link/src/obj-nes-100/firmware.stm').stat().st_mtime
                q=points[k]=load(pair)
                e=load(OUT/'recheck'/n/(k+'.json'))
                assert v['seal_us']==q['seal_us']==e['seal_us']
                assert len(q['display_ms'])==2 and abs(sum(q['display_ms'])-q['ack_pair_ms'])<0.01
                q.update(e0=e['e0'],e8=e['e8'],e9=e['e9'],repeat=e['queries']['repeat'],pre=q['display_ms'][0],target=q['display_ms'][1],
                        late_prior=int(q['lines'][1]>246),late_target=int(q['lines'][2]>246))
            assert len(points)==8
            avg=averages([{k:v for k,v in q.items() if isinstance(v,(float,int))} for q in points.values()])
            r['paired'][n][label]=dict(points=points,average=avg)
    r['nearby']={n:{str(end):collect(n,[end],(8000,10000),True) for end in (1470,2910,2970)}
                 for n in ('base','early','early_long','early_drain_long','idle_early','idle')}
    r['factorial']={n:{str(end):collect(n,[end],(8000,10000)) for end in (1470,2910,2970)} for n in names}
    r['previous_e1_shift_us']={}
    for phase in (500,1000,2000):
        d=r['previous_e1_shift_us'][phase]={}
        for n in ('base','early'):
            d[n]={p.stem:load(p) for p in sorted((OUT/f'lag{phase}'/'pair'/n).glob('*-34000.json'))}
            assert len(d[n])==4
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1384.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,RTL,out,guide,previous,OUT.parent/'nes-window1380',LAST)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1384.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])

if __name__=='__main__':package(sys.argv[1])
