# SPDX-License-Identifier: MIT
"""Gate the common ARM update and recheck the existing 27-image set."""
from prepare_fps1407 import OUT,BASE,LAST06,RTL,REPO,sys
from package_fps1388 import load,finish,json

def package(arm):
    from phase_fps1404 import board
    hw=load(REPO/'analysis/nes-hardware1398.json')
    r=dict(edition=1407,archives={},hardware1398=hw['hardware1398'],
           hardware1403=load(REPO/'analysis/nes-hardware1403.json')['hardware1403'],hardware1404=load(REPO/'analysis/nes-hardware1404.json')['hardware1404'],hardware1405=load(REPO/'analysis/nes-hardware1405.json')['hardware1405'],hardware1406=load(REPO/'analysis/nes-hardware1406.json')['hardware1406'],hardware1407=None,
           physical_baseline=hw['focus']['1398'],build=dict(arm=arm.name,board='1404/fit01',baseline=1406,historical_grid=1398),
           test_only=True, verified=load(RTL/'verified.json'),
           scope='Three generations at preset input offsets, CPI2 and a single pass of 65816 service feedback. Timing controls use 1406. Legacy pixel and bank controls retain 1398. Independent samples, no continuous FPS estimate.')
    r['board']=board()
    r['runs']=load(OUT/'results.json')
    assert r['runs']['selected']==arm.name
    assert len(r['runs']['late']['profiles'])==18
    for k in ('sender','follow','depth','memory','backdrop'):r[k]=load(arm/(k+'.json'))
    assert r['depth']==dict(total=226,admit=133,over=93)
    assert r['memory']==dict(debug=76,release=76)
    assert len(r['sender'])==6 and sum(v['blocks'] for v in r['sender'].values())==328
    for slot in (6,7):
        assert r['follow'][str(slot)]['frame']==1+r['follow'][str(slot-5)]['frame']
    r['summary']=r['runs'].pop('summary')
    assert len(r['summary']['cases'])==68
    assert not r['summary']['slower']
    assert r['summary']['main'][1]['vb']<r['summary']['main'][0]['vb']
    for k in ('first','second'):
        a,b=r['summary'][k]
        assert all(b[x]<a[x] for x in ('ready','returned','seal'))
    for key,(_,row) in r['summary']['cases'].items():
        if key.startswith('1585/'):
            assert (row['vb'],row['pre'])==(2,576) and row['line']<=246,(key,row)
    for k in (arm.name,'release'):
        v=r['runs']['late']['regular'][k]
        assert v['vb']<=140 and not v['after246'],(k,v)
        for tag,c in r['runs']['late']['profiles'].items():
            ref='pages' if k==arm.name else 'previous_release'
            assert c[k]['vb']<=c[ref]['vb'],(tag,k,c)
            if not tag.endswith('-8000'):
                assert c[k]['vb']==10 and not c[k]['after246']
    for mode in ('debug','release'):
        for f in ['nes_plan_service200.c','nes_native_sink165.c']:
            assert (arm/mode/'link/src'/f).read_bytes()==(LAST06/'pages'/mode/'link/src'/f).read_bytes()
    for k in ('observer','handshake'):r[k]=load(arm/(k+'.json'))
    r['start']={}
    for m in ('debug','release'):
        run=load(arm/'first'/f'10-{m}'/'stats.json')
        assert len(run['phase'])==16 and max(x['line'] for x in run['phase'])<=246
        assert r['observer'][arm.name][m]['early']==[57,212,0]
        assert all(r['observer'][arm.name][m][x][-1]==2 for x in ('held','reverse','stall'))
        r['start'][m]=run['phase']
    r['order']=load(arm/'order.json')
    r['d2_tests']=load(arm/'d2_tests.json')
    for mode in ('debug','release'):
        assert r['order'][mode]==dict(records=2961,masks=256,boundary=240)
        assert {f:k['d3'] for f,k in r['d2_tests'][mode].items()}==dict(clean=3,stall=3,token=2,crc=2)
        src=arm/mode/'link/src'
        assert (src/'sgb.c').read_bytes()==(BASE/mode/'link/src/sgb.c').read_bytes()
        assert (src/'obj-nes-100/firmware.stm').stat().st_size<=212992

    for k in ('windows','focus','checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','equal','samples','scene','poison'):
        r[k]=load(arm/(k+'.json'))
    assert r['timer']['replay']['stop_cold_replay'] and r['timer']['replay']['identity_rejected']
    for mode in ('debug','release'):
        pixels=r['pixels-'+mode]
        assert len(pixels)==9 and all(not s['reconstructed_mismatches'] for s in pixels.values())
        assert r['cross']['scroll'][mode]['identity'] and r['cross']['scroll'][mode]['stop']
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
    for case in r['banks'].values():
        for a,b,c in zip(case['before'],case['after'],case['full'],strict=True):
            assert a['visible']==b['visible']==c['visible']
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1407.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    installed=load(REPO/'analysis/nes-fps1406.json')
    assert installed['verified']==r['verified']
    finish(r,arm,RTL,out,guide,installed,OUT.parent/'nes-window1380',LAST06)
    for a in r['archives'].values():assert a['changed']==['firmware.stm'] and a['images']==27
    for mode,info in r['archives'].items():
        assert info['zip']==f"NES-{r['edition']}-{mode.upper()}-SD-ROOT.zip"

    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1407.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1])
