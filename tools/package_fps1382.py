# SPDX-License-Identifier: MIT
"""Compare actual ARM links and the two queue models. Package only the verified link."""
from arm_fps1382 import OUT,LAST,RTL,NAME,REPO,sys
from package_fps1381 import summarize,finish,sha,statistics,json

def load(path):
    return json.loads(path.read_bytes())

def mean(values):
    return round(statistics.mean(values),4)

def timing():
    previous=load(REPO/'analysis/nes-fps1381.json')
    table={}
    for trial in ('both','early','short','burst','map12','map15','first12','union15',
                  'ack12','ack15','ackfirst','map13','map14','queued'):
        old=trial in ('both','early','short','burst')
        data=table[trial]=summarize((LAST if old else OUT)/trial)
        if old:assert data==previous['timing'][trial]
        for mode,row in data.items():
            control=table['both'][mode]['points']
            row['changes']={name:q['vb']-control[name]['vb'] for name,q in row['points'].items()
                            if q['vb']!=control[name]['vb']}
            stats=[]
            for name,q in row['points'].items():
                info=load(OUT/'stats'/trial/(name+'.json'))
                assert info['trace']==q['trace'] and q['line']<=255
                assert q['last_d2_us']==control[name]['last_d2_us'] and q['ea_us']==control[name]['ea_us']
                if '1470' not in name:
                    jobs=info['tiles']
                    stats.append(dict(**info['queries'],batches=len({j['issued'] for j in jobs}),
                        rom_wait_us=info['grant_wait']/22,service_us=sum(j['service'] for j in jobs)/21.47727,
                        tile_span_us=(jobs[-1]['ready']-jobs[0]['issued'])/22,
                        submit_us=(jobs[-1]['submit']-jobs[0]['issued'])/22))
            assert len(stats)==16
            row['tiles45']={k:mean(x[k] for x in stats) for k in stats[0]}
    return table

def service():
    table={}
    for trial in ('both','early','short','burst','map15','ack15','ack12','first12','ackfirst','map13','map14','queued','union15'):
        points={f.stem:load(f) for f in sorted((OUT/'returns'/trial).glob('*.json'))}
        assert len(points)==8,trial
        averages={k:mean(x[k] for x in points.values()) for k in next(iter(points.values())) if k!='queries'}
        table[trial]=dict(points=points,average=averages)
        if trial in ('both','early','short','burst','map14','map15'):
            for key,data in points.items():
                replay=load(OUT/'recheck'/trial/(key+'.json'))
                display=replay.pop('consumer')
                assert replay==data and display['line']<=255
                data['consumer']=display
            displays=[p['consumer'] for p in points.values()]
            table[trial]['consumer']=dict(mean_ms=mean(d['ack_interval_ms'] for d in displays),
                late=sum(d['line']>246 for d in displays),vb=[d['vb'] for d in displays])
    return table

def package(trial):
    arm=OUT/trial
    previous=load(REPO/'analysis/nes-fps1381.json')
    hw=load(REPO/'analysis/nes-hardware1381.json')
    r=dict(edition=1382,archives={},hardware1380=hw['hardware1380'],hardware1381=hw['hardware1381'],hardware1382=None,
           build=dict(arm=trial,board='1379/'+RTL.name,baseline=1380),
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
    r['timing']=timing()
    r['service']=service()
    for m in ('debug','release'):
        selected=r['timing'][trial][m]
        control=r['timing']['both'][m]
        assert selected['sha256']==r['checks'][m]['sha256']
        for k in ('e8','ack_interval_ms'):
            assert selected['45-50'][k]<control['45-50'][k]
    for k in ('first_to_seal_us','service_us','tile_ready_us','e8','spi_cost_us'):
        assert r['service'][trial]['average'][k]<r['service']['both']['average'][k]
    assert r['service'][trial]['consumer']['mean_ms']<r['service']['both']['consumer']['mean_ms']
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1382.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,RTL,out,guide,previous,OUT.parent/'nes-window1380',LAST)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1382.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])

if __name__=='__main__':package(sys.argv[1])
