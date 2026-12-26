# SPDX-License-Identifier: MIT
"""Compare schedules with the 1380 D1 corpus, then verify the two SD roots."""
from arm_fps1381 import OUT,OLD,RTL,NAME,REPO,sys
from package_fps1380 import finish,sha,statistics,json
import re

def summarize(root):
    rows={}
    for mode in ('debug','release'):
        fw=root/mode/'link/src/obj-nes-100/firmware.stm'
        data=rows[mode]=dict(bytes=fw.stat().st_size,sha256=sha(fw.read_bytes()))
        points={}
        for end in (1470,-1470,2910,2970,-2970,3000):
            for ready in (0,8000,10000,14000):
                key=f'{mode}-{end}-16000-{ready}'
                path=root/'timed'/key
                q=json.loads((path/'result.json').read_bytes())
                assert (path/'result.json').stat().st_mtime>=fw.stat().st_mtime
                v=q['intervals']['0']
                assert 1<=v['vb']<=4
                points[key]=dict(**v,seal_tx_us=q['seal'],ea_us=q['ea'],last_d2_us=q['d2'],
                                 e8=q['stats'].get('e8',0),trace=q['output'])
        for label,group in [('20-25',[v for k,v in points.items() if '1470' in k]),
                            ('45-50',[v for k,v in points.items() if '1470' not in k]),
                            ('all',list(points.values()))]:
            row=data[label]={k:round(statistics.mean(v[k] for v in group),4)
                  for k in ('ack_interval_ms','seal_head','seal_tx_us','last_d2_us','ea_us','e8','preseal')}
            row.update(vb=[sum(v['vb']==i for v in group) for i in range(1,5)],
                       late=sum(v['line']>246 for v in group),max_line=max(v['line'] for v in group))
        data['points']=points
    return rows

def package(trial):
    arm=OUT/trial
    previous=json.loads((REPO/'analysis/nes-fps1380.json').read_bytes())
    hw=json.loads((REPO/'analysis/nes-hardware1380.json').read_bytes())['hardware1380']
    r=dict(edition=1381,archives={},hardware1380=hw,hardware1381=None,
           build=dict(arm=trial,board='1379/'+RTL.name,baseline=1380),
           scope='D1 replay, ARM firmware, modeled SPI and Mesen 65816. No physical FPS claim.')
    for k in ('checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','equal','samples','scene'):
        r[k]=json.loads((arm/(k+'.json')).read_bytes())
    for key,ref,count in (('scene','prior',2),('samples','previous',5)):
        assert len(r[key])==count
        for name,case in r[key].items():
            assert case['debug']==case['release']
            assert case['debug']['screen']==case[ref]['screen']
            assert case['debug']['reconstructed_mismatches']==(41 if name=='u2940' else 0)
    r['verified']=json.loads((RTL/'verified.json').read_bytes())
    assert r['verified']==previous['verified']
    assert r['verified']['image_sha256']==sha((RTL/NAME).read_bytes())
    for case in r['banks'].values():
        for a,b,c in zip(case['before'],case['after'],case['full'],strict=True):
            assert a['visible']==b['visible']==c['visible']
    log=(OUT/'lease/late-vsim.log').read_text(errors='replace')
    runs=re.findall(r'SUMMARY lead=(\d+) scene=(\d) phase=(\d) v=1379 starts=2 drops=0 abort=-\d+ restart=(\d+)',log)
    assert sorted(tuple(map(int,x)) for x in runs)==[(lead,s,p,t) for lead,t in [(4097,1440048),(4098,1082680)] for s in range(2) for p in range(2)]
    r['lease']=runs
    r['timing']={k:summarize(OUT/k) for k in dict.fromkeys(
        ['word','map','meta','both','join','wide','batch','pair','group','full','lead','spread','prefix','short','rows',
         'early','left','contiguous','dual',trial])}
    for m in ('debug','release'):
        selected=r['timing'][trial][m]
        control=r['timing']['both'][m]
        assert selected['sha256']==r['checks'][m]['sha256']
        for section in ('20-25','45-50'):
            assert selected[section]['ack_interval_ms']<control[section]['ack_interval_ms']
        for k,v in r['timing']['both'][m]['points'].items():
            old=previous['timing']['copy'][m][k]
            assert v['trace']==old['output']
            assert all(v[z]==val for z,val in old['intervals']['0'].items())
            new=selected['points'][k]
            assert new['vb']<=v['vb'] and new['line']<=255
            assert new['last_d2_us']==v['last_d2_us'] and new['ea_us']==v['ea_us']
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1381.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,RTL,out,guide,previous,OLD,OLD)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1381.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])

if __name__=='__main__':package(sys.argv[1])
