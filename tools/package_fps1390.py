# SPDX-License-Identifier: MIT
"""Gate the common ARM update and recheck the existing 27-image set."""
from prepare_fps1390 import OUT,BASE,LAST,RTL,REPO,sys
from package_fps1388 import check_board,load,finish,json
from statistics import mean
from hashlib import sha256

groups={
    '25-30':[(1646,q) for q in (8000,12500,13000,14000)],
    '45-50':[(-2970,q) for q in (8000,12000,13000)]+[(2873,14000),(2910,8000),(2970,10000),(3000,14000)],
    'control':[(1862,19000),(1862,27500),(2110,25500),(3320,19000),(3338,7000),(3338,58000)]}
def row(name,mode,end,offer):
    case=f'{end}-{offer}-{mode}'+('-dirty' if end==1646 else '')
    path=OUT/'timing'/name/case
    data=load(path/'row.json')
    data['feedback']=load(path/'receipt.json')
    return data

def timing(r,arm):
    r['labels']=dict(base='1388 arm08',all='1389 arm04',rx='input only',palette='palette only',oam='expanded OAM only',arm05='1390')
    r['trials']={}
    for name in r['labels']:
        path={'base':BASE,'all':LAST/'arm04'}.get(name,OUT/name)
        r['trials'][name]={mode:sha256((path/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()).hexdigest()
            for mode in (['debug'] if name in ('rx','palette','oam') else ['debug','release'])}
    for mode in ('debug','release'):
        assert r['trials'][arm.name][mode]==r['checks'][mode]['sha256']
    r['isolated']={}
    for end,offer in [(1646,12500),(-2970,12000),(1646,13000),(-2970,13000),(3320,19000)]:
        rows={name:row(name,'debug',end,offer) for name in r['labels']}
        assert len({q['tile_order'] for q in rows.values()})==1
        assert rows['rx']['payloads']==rows['base']['payloads']
        # The first two cold frames cannot reuse OAM. Their palette
        # encoding differs, so compare the third wire layout separately.
        assert rows['oam']['wire']==rows['all']['wire']
        assert '9.4' in rows['all']['service']
        assert rows['palette']['payloads']==rows[arm.name]['payloads']
        assert '9.4' in rows['oam']['service'] and '9.4' not in rows[arm.name]['service']
        r['isolated'][f'{end}-{offer}']=rows
    r['timing']={}
    late=r['late_lines']={}
    for label,pairs in groups.items():
        batch={}
        for end,offer in pairs:
            for mode in ('debug','release'):
                k=f'{end}-{offer}-{mode}'
                values=batch[k]={name:row(name,mode,end,offer) for name in ('base','all',arm.name)}
                assert len({v['tile_order'] for v in values.values()})==1
                new=values[arm.name]
                assert new['post_e0']<values['all']['post_e0']
                assert new['consumer']['vb']<=min(values[name]['consumer']['vb'] for name in ('base','all'))
                if new['consumer']['line']>246:late[k]=new['consumer']['line']
        totals={}
        for name in ('base','all',arm.name):
            series=[v[name] for v in batch.values()]
            avg=lambda f:round(mean(f(v) for v in series),4)
            totals[name]=dict(conditions=len(series),vb=sum(v['consumer']['vb'] for v in series),
                ack_ms=avg(lambda v:v['consumer']['ack_interval_ms']),seal_head_ms=avg(lambda v:v['consumer']['seal_head']),
                e0_fixed=avg(lambda v:v['post_e0']),e0_feedback=avg(lambda v:v['feedback']['e0']),
                observe_us=avg(lambda v:v['feedback']['observe_us']),e0_ms=avg(lambda v:v['feedback']['wire_ms']))
        r['timing'][label]=dict(totals=totals,batch=batch)
        print(label,totals)
    assert late=={'2970-10000-debug':253,'2970-10000-release':253,'1862-27500-debug':250,'1862-27500-release':252}
    r['capture']={k:len(x) for k,x in load(OUT/'bus/u1646/d1.json').items()}
    assert r['capture']==dict(u1642=19,u1644=19,u1646=19)
    writes=load(OUT/'capture/writes.json')
    for start in (1642,1644):
        assert [a for f,a,*_ in writes if start<=f<start+2]==list(range(1248,1280))
    assert len(r['poison'])==6
    r['pace']={}
    for trial in ('arm01','arm02','arm03','arm04','arm05'):
        r['pace'][trial]={}
        for end,offer in [(3338,7000),(2110,25500)]:
            for mode in ('debug','release'):
                c=load(OUT/'timing'/trial/f'{end}-{offer}-{mode}'/'row.json')['consumer']
                r['pace'][trial][f'{end}-{mode}']=[c['vb'],c['line'],c['ack_interval_ms']]

def package(arm):
    previous=load(REPO/'analysis/nes-fps1389.json')
    hw=load(REPO/'analysis/nes-hardware1389.json')
    r=dict(edition=1390,archives={},hardware1389=hw['hardware1389'],hardware1390=None,
           physical_baseline=hw['focus']['1389'],build=dict(arm=arm.name,board='1388/fit02',baseline=1388),
           scope='Shared ARM, unchanged board. Three-generation traces, simulated DWT at CPI2, fixed ACK and block phases, Mesen 65816. No hardware FPS prediction.',
           verified=load(RTL/'verified.json'),feedback='Replay final ACK once with the same ARM output. Other credits modeled. Inputs are phase probes, not contiguous sessions.')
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
    timing(r,arm)
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1390.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,RTL,out,guide,previous,OUT.parent/'nes-window1380',LAST)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1390.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1])
