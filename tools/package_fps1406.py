# SPDX-License-Identifier: MIT
"""Gate the common ARM update and recheck the existing 27-image set."""
from prepare_fps1406 import OUT,BASE,LAST,RTL,REPO,sys
from package_fps1388 import check_board,load,finish,json
from statistics import mean
from collections import Counter

def partition(rows):
    """Keep setup and inter-DMA waiting separate from actual DMA."""
    def post(x):
        return [d for d in x['dma'] if d[0] >= x['seal_head']]

    def avg(fn):
        return round(mean(fn(x) for x in rows), 5)

    for x in rows:
        assert post(x)
        assert sum(d[4] for d in x['dma'] if d[0] < x['seal_head']) == x['preseal']
    return dict(
        n=len(rows),
        preseal_bytes=avg(lambda x: x['preseal']),
        tile_ms=avg(lambda x: x['tile_return_ms'][-1]),
        residual_bytes=avg(lambda x: sum(d[4] for d in post(x))),
        head_to_first_ms=avg(lambda x: post(x)[0][0] - x['seal_head']),
        dma_ms=avg(lambda x: sum(d[1]-d[0] for d in post(x))),
        between_ms=avg(lambda x: sum(b[0]-a[1] for a,b in zip(post(x),post(x)[1:]))),
        long_breaks=avg(lambda x: sum(b[0]-a[1]>10 for a,b in zip(post(x),post(x)[1:]))),
        tail_ms=avg(lambda x: x['ack_interval_ms'] - post(x)[-1][1]),
        seal_to_ack_ms=avg(lambda x: x['ack_interval_ms'] - x['seal_head']),
        ack_ms=avg(lambda x: x['ack_interval_ms']),
        vb=sum(x['vb'] for x in rows),
        after246=sum(x['line']>246 for x in rows),
        queue=sum(x['e0'] for x in rows))

sweep=[f'849/{i}' for i in range(14500,17001,500)]

pairs=['849/14000','849/16000','851/151000','855/151000','851/0','855/0','1583/26000','1585/133000','1588/133000',
       '2012/8000','2014/8000','1827/12000','1862/27500','2110/26000','2319/37320','1470/9000','2873/14000','3320/19000','3338/7000']
edge=['2012/0','2014/0','2012/14000','2014/14000','3338/26000','3320/26000']
def evaluate(r,arm):
    from compare_fps1406 import analyze
    r['summary']=analyze(arm,pairs+edge+sweep)

def package(arm):
    from phase_fps1404 import board
    assert arm.name=='pages'
    hw=load(REPO/'analysis/nes-hardware1398.json')
    r=dict(edition=1406,archives={},hardware1398=hw['hardware1398'],
           hardware1403=load(REPO/'analysis/nes-hardware1403.json')['hardware1403'],hardware1404=load(REPO/'analysis/nes-hardware1404.json')['hardware1404'],hardware1405=load(REPO/'analysis/nes-hardware1405.json')['hardware1405'],hardware1406=None,
           physical_baseline=hw['focus']['1398'],build=dict(arm=arm.name,board='1404/fit01',baseline=1404,historical_grid=1398),
           test_only=True, verified=load(RTL/'verified.json'),
           scope='Three generations at preset input offsets, CPI2 and a single pass of 65816 service feedback. Timing controls use 1404. Legacy pixel and bank controls retain 1398. Independent samples, no continuous FPS estimate.')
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
    evaluate(r,arm)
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
    guide=(REPO/'docs/nes-fps1406.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    installed=load(REPO/'analysis/nes-fps1405.json')
    assert installed['verified']==r['verified']
    finish(r,arm,RTL,out,guide,installed,OUT.parent/'nes-window1380',OUT.parent/'nes-window1405')
    for a in r['archives'].values():assert a['changed']==['firmware.stm'] and a['images']==27
    for mode,info in r['archives'].items():
        assert info['zip']==f"NES-{r['edition']}-{mode.upper()}-SD-ROOT.zip"

    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1406.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1])
