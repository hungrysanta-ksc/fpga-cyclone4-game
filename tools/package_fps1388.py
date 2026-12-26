# SPDX-License-Identifier: MIT
"""Check queries, bank receipts, transfer timing and tile reuse. Package only the verified link."""
from prepare_fps1388 import TREE, OUT,LAST,BASE,RTL,NAME,REPO,sys
from package_fps1381 import finish,sha,json

from package_boards1311 import passed
from hardware_fps1388 import summary,Path
from bus_fps1387 import cases
from statistics import mean
from package_nes_kirby1027 import timing
from package_boards1317 import paths

def check_board(root,r):
    fit=r['verified']
    assert all(fit[k]==v for k,v in timing(root/'fit').items())
    assert fit['rbf_sha256']==sha((root/'fit/board.rbf').read_bytes())
    assert fit['LAB']<=963 and fit['M9K']<=56 and fit['STA_checks']==57 and fit['min_slack_ns']>0
    assert fit['image_sha256']==sha((root/NAME).read_bytes())
    r['unconstrained']=paths(root/'fit')
    assert r['unconstrained']==paths(RTL/'fit')
    for rel in ('nes_native_planes165.sv','nes_native_frame201.sv','nes_sink_bus165.sv','nes_geometry_sender653.sv','nes_native_capture201.sv','nes_checkpoint_memory.sv','nes_live_joint.sv','nes_chr_snapshot.sv','nes_plan_batch206.sv','nes_capture_lease201.sv','nes_native_export203.sv','nes_native_spi165.sv','nes_input_times1035.sv'):
        assert (root/TREE/rel).read_bytes()==(root/'fit/inputs'/rel).read_bytes()
    r['guards']=[passed(root,'checkpoint','cart SPI'),passed(root,'boundary','dual-clock')]
    for family in ('192','mx195','mx195s'):
        r['guards']+=[passed(root,'shared-snapshot-'+family,'M9K'),passed(root,'shared-tile-'+family,'mixed tile')]
        r['guards']+=[passed(root,'snapshot-'+family,'M9K'),passed(root,'tile-'+family,'mixed tile')]
    for k in ('mxr','192','191','sh2u'):
        for phase in (1,2):
            r['guards'].append(passed(root,f'pages-{k}-{phase}',f'export1372 early=1 phase={phase}'))
            r['guards'].append(passed(root,f'clean-{k}-{phase}','clean1386'))
    for k,t in [('dots','dots1375'),('timing','timing1386'),('groups','groups1386'),
                ('groups-sh2u','groups1386'),('epoch','epoch1379'),('d1','input1380')]:
        r['guards'].append(passed(root,k,t))
    for k,t in [('repair','repair1387'),('gate','gate1387')]:
        r['guards'].append(passed(root,k,t))
    r['guards'].append(passed(root,'edge','edge1388'))
    assert 'PASS mixed' in (root/'job.log').read_text(errors='replace')
    r['guards'].append(passed(root/'mixed','d1','input1380'))
    assert 'PASS wire' in (root/'job.log').read_text(errors='replace')
    r['d1']={k:len(v) for k,v in load(root/'d1.json').items()}
    assert r['d1']==dict(u2867=18,u2870=19,u2873=18)

def load(path):
    return json.loads(path.read_bytes())

def package(trial,job,folder):
    root=OUT/job
    arm=OUT/trial
    previous=load(REPO/'analysis/nes-fps1387.json')
    hw=load(REPO/'analysis/nes-hardware1387.json')
    r=dict(edition=1388,archives={},hardware1387=hw['hardware1387'],hardware1388=None,
           build=dict(arm=trial,board=job,baseline=1387),
           scope='Questa SPI/receipt/gate checks and four sampled generation sequences, linked ARM synthetic peer. No physical FPS claim.')
    for k in ('windows','focus','checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','equal','samples','scene'):
        r[k]=load(arm/(k+'.json'))
    for key,ref,count in (('scene','prior',2),('samples','previous',5)):
        assert len(r[key])==count
        for name,case in r[key].items():
            assert case['debug']==case['release']
            assert case['debug']['screen']==case[ref]['screen']
            assert case['debug']['reconstructed_mismatches']==(41 if name=='u2940' else 0)
    assert r['checks']['release']['sha256']!=load(REPO/'analysis/nes-fps1387.json')['archives']['release']['flash_sha256']
    for row in r['windows'].values():assert row['base']==row['debug']==row['release']
    for row in r['equal'].values():assert row['base']==row[trial+'debug']==row[trial+'release']
    assert set(r['windows'])=={'2779','2873'}
    assert [r['focus'][i]['generation'] for i in ('8','9')]==[2,3]
    r['physical_baseline']=summary(Path(folder),1387,hw['1387']['runs'])
    writes=load(LAST/'capture/writes.json')
    trace=r['writes']={}
    for a,b in ((1800,2400),(3300,3375)):
        events=[w for w in writes if a<=w[0]<b]
        z=trace[a]=dict(bytes=len(events),frames=len(set(x[0] for x in events)))
        for step in (2,3,4):
            groups=[len({w[1]>>7 for w in events if j<=w[0]<j+step}) for j in range(a,b-step+1)]
            z[step]=dict(unchanged=groups.count(0),single=groups.count(1),multiple=sum(g>1 for g in groups))
    assert trace[3300]['frames']==41 and trace[3300]['bytes']==1312
    for f in (1828,2316):
        assert sorted(w[1] for w in writes if f<=w[0]<f+3)==list(range(4096))
    masks=load(LAST/'capture/mask.json')
    r['disabled_uploads']={}
    for n in (1829,1830,2317,2318):
        mask=[v for f,addr,v,dot,prev in masks if (f,dot)<(n,7*341+257)][-1]
        ticks=[dot for f,addr,v,dot,prev in writes if f==n and 7*341<=dot<7*341+257]
        assert mask&24==0 and len(ticks)>=2
        r['disabled_uploads'][n]=dict(mask=mask,line7_store_dots=[d-7*341 for d in ticks])
    r['verified']=load(root/'verified.json')
    check_board(root,r)
    assert r['verified']['image_sha256']==sha((root/NAME).read_bytes())
    for case in r['banks'].values():
        for a,b,c in zip(case['before'],case['after'],case['full'],strict=True):
            assert a['visible']==b['visible']==c['visible']
    r['screens']={}
    rows=r['replays']={}
    for seq in cases:
        for n in seq:
            k='u'+str(n)
            v=r['screens'][k]=load(arm/(k+'-visible.json'))
            assert v['debug']==v['release'] and v['debug']['screen']==v['before']['screen']
        for t in ([7000,19000,24000,31139,37320,40640,58000] if seq[-1]==3338 else [19000,31139]):
            for m in ('debug','release'):
                k=f'{seq[-1]}-{t}-{m}'
                v=rows[k]=load(arm/(k+'.json'))
                assert v['frames']==list(seq) and v['ready']==t and v['mode']==m
                v['phase_sensitivity_only']=t==31139 and seq[-1]!=3338
                if t==19000:
                    for x,y,z in zip(*v['banks'].values(),strict=True):
                        assert x['visible']==y['visible']==z['visible']
                a,b=v['before'],v['after']
                if seq[-1]==3338:
                    assert [a['tile_bytes'],b['tile_bytes']]==[752,560]
                    assert b['consumer']['vb']<=a['consumer']['vb']
                else:
                    assert a['tile_order']==b['tile_order'] and a['payloads']==b['payloads']
                for u in (a,b):
                    u['sum_job_ms']=round(sum(q['ready']-q['issued'] for q in u['tiles'])/22000,5)
                    u['e8_calls']=sum(u['queries'][k] for k in ('valid','busy','repeat','empty'))
                    c=u['consumer']
                    post=[(x,y) for x,y,*_ in c['dma'] if x>=c['seal_head']]
                    u['largest_between_dma_ms']=round(max(x-b for (_,b),(x,_) in zip(post,post[1:])),5)
                    assert c['line']<=246
    for name,case in r['cross'].items():
        if name=='scroll':continue
        for mode in ('debug','release'):
            assert case[mode]['plan']==case['before']['plan']
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1388.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,root,out,guide,previous,OUT.parent/'nes-window1380',LAST,prior_board=RTL)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1388.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])

if __name__=='__main__':package(*sys.argv[1:])
