# SPDX-License-Identifier: MIT
"""Check partial repairs, input timing and tile reuse. Package only the verified link."""
from prepare_fps1387 import TREE, OUT,LAST,BASE,RTL,NAME,REPO,sys
from package_fps1381 import finish,sha,json

from package_boards1311 import passed
from hardware_fps1387 import summary,Path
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
    for rel in ('nes_geometry_sender653.sv','nes_native_capture201.sv','nes_checkpoint_memory.sv','nes_live_joint.sv','nes_chr_snapshot.sv','nes_plan_batch206.sv','nes_capture_lease201.sv','nes_native_export203.sv','nes_native_spi165.sv','nes_input_times1035.sv'):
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
    for label in ('old','new'):
        r['guards'].append(passed(root/label,'d1','input1380'))
    assert 'PASS wire' in (root/'job.log').read_text(errors='replace')
    r['d1']={k:len(v) for k,v in load(root/'d1.json').items()}
    assert r['d1']==dict(u2867=18,u2870=19,u2873=18)

def load(path):
    return json.loads(path.read_bytes())

def package(trial,job,folder):
    root=OUT/job
    arm=OUT/trial
    previous=load(REPO/'analysis/nes-fps1386.json')
    hw=load(REPO/'analysis/nes-hardware1386.json')
    r=dict(edition=1387,archives={},hardware1386=hw['hardware1386'],hardware1387=None,
           build=dict(arm=trial,board=job,baseline=1386),
           scope='Questa SPI/receipt/gate checks and four sampled generation sequences, linked ARM synthetic peer. No physical FPS claim.')
    for k in ('windows','focus','checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','equal','samples','scene'):
        r[k]=load(arm/(k+'.json'))
    for key,ref,count in (('scene','prior',2),('samples','previous',5)):
        assert len(r[key])==count
        for name,case in r[key].items():
            assert case['debug']==case['release']
            assert case['debug']['screen']==case[ref]['screen']
            assert case['debug']['reconstructed_mismatches']==(41 if name=='u2940' else 0)
    assert r['checks']['release']['sha256']!=load(REPO/'analysis/nes-fps1386.json')['archives']['release']['flash_sha256']
    for row in r['windows'].values():assert row['base']==row['debug']==row['release']
    for row in r['equal'].values():assert row['base']==row[trial+'debug']==row[trial+'release']
    assert set(r['windows'])=={'2779','2873'}
    assert [r['focus'][i]['generation'] for i in ('8','9')]==[2,3]
    r['physical_baseline']=summary(Path(folder),1386,hw['1386']['runs'])
    writes=load(OUT/'capture/writes.json')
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
    r['verified']=load(root/'verified.json')
    check_board(root,r)
    assert r['verified']['image_sha256']==sha((root/NAME).read_bytes())
    for case in r['banks'].values():
        for a,b,c in zip(case['before'],case['after'],case['full'],strict=True):
            assert a['visible']==b['visible']==c['visible']
    r['reference']=load(arm/'reference.json')
    assert len(r['reference'])==12
    r['phase_test']=load(arm/'edge.json')
    assert len(r['phase_test'])==8
    rows=r['replays']={}
    r['screens']={}
    streams=[load(root/name/'d1.json') for name in ('old','new')]
    for seq in cases:
        for n in seq:
            k='u'+str(n)
            v=r['screens'][k]=load(arm/(k+'-visible.json'))
            assert v['debug']==v['release'] and v['debug']['screen']==v['before']['screen']
            assert [z[1] for z in streams[0][k]]==[z[1] for z in streams[1][k]]
        for t in (7000,19000):
            for m in ('debug','release'):
                k=f'{seq[-1]}-{m}-{t}'
                v=rows[k]=load(arm/(k+'.json'))
                assert v['keys']==['u'+str(n) for n in seq] and v['ready']==t and v['mode']==m
                if t==7000 and m=='debug':
                    for x,y,z in zip(*v['checks'].values(),strict=True):
                        assert x['visible']==y['visible']==z['visible'] and y==z
    for v in [*r['reference'],*rows.values(),*r['phase_test']]:
        a,b=v['before'],v['after']
        assert a['payloads']==b['payloads'] and a['tile_order']==b['tile_order']
        for key in ('d1_bytes','blocks'):
            assert a['input'][key]==b['input'][key]
    r['summary']={}
    for label,group in [('reference',r['reference']),('30-40',list(rows.values())[:8]),('55',list(rows.values())[8:])]:
        dst=r['summary'][label]={}
        for method in ('before','codec','after'):
            if method not in group[0]:continue
            src=[v[method] for v in group]
            q=dst[method]={k:round(mean(v['input'][k] for v in src),4) for k in src[0]['input']}
            if method!='codec':
                q['vb_sum']=sum(v['consumer']['vb'] for v in src)
                q['avg_ack_ms']=mean(v['consumer']['ack_interval_ms'] for v in src)
    for name,case in r['cross'].items():
        if name=='scroll':continue
        for mode in ('debug','release'):
            assert case[mode]['plan']==case['before']['plan']
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1387.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,root,out,guide,previous,OUT.parent/'nes-window1380',LAST,prior_board=RTL)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1387.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])

if __name__=='__main__':package(*sys.argv[1:])
