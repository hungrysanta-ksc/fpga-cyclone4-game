# SPDX-License-Identifier: MIT
"""Gate the common ARM update and recheck the existing 27-image set."""
from prepare_fps1404 import OUT,BASE,LAST,RTL,REPO,sys
from package_fps1388 import check_board,load,finish,json
from statistics import mean
from collections import Counter

pairs='855/151000 1588/133000 851/151000 1585/133000 851/0 855/0 1585/0 1588/0 3320/19000 3338/7000 1470/9000 2873/14000 849/14000 1583/26000 -1470/8500 1470/23000 1470/19000 2873/26000 2910/8000 1825/15000 1827/12000 1862/27500 2110/26000 2319/37320 855/3000 1588/3000 3338/20000 3320/7000'.split()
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

edge="2110/26500 2110/26750 2110/27000 1862/28650 1862/28900 1862/28400 2110/26250 1862/28150 3320/26000 3320/27000 3320/28000 3320/29000 3320/30000 3338/26000 3338/27000".split()
sweep=[f'849/{i}' for i in range(14500,17001,500)]

def samples(trial,kind):
    grid={}
    for k in dict(main=pairs,edge=edge,sweep=sweep)[kind]:
        for mode in ('debug','release'):
            case=k.replace('/','-')+'-'+mode
            root,name=OUT,trial
            if trial=='base' and kind=='main':root=OUT.parent/'nes-window1399'
            if trial=='base' and kind=='edge':root,name=OUT.parent/'nes-window1401','small'
            if trial=='base' and kind=='sweep':root=OUT.parent/'nes-window1402'
            f=root/'timing'/name/case
            y=load(f/'row.json')
            x=load(root/'credit'/name/case/'result.json')
            x.update(tile_bytes=y['tile_bytes'],descriptors=len(y['tiles']),wire=y['wire'],
                     first_e9_us=y['e9_us'][0],producer_ms=y['producer_ms'])
            if trial!='base':
                x['feedback']=load(f/'receipt.json')
                assert x['feedback']['semantic_baseline']
            grid[case]=x
    return grid

def evaluate(r,arm):
    r['timings']={}
    sums=r['summary']={}
    for kind in ('main','edge','sweep'):
        b=samples('base',kind)
        c=samples(arm.name,kind)
        r['timings'][kind]={'base':b,arm.name:c}
        for case in b:
            assert b[case]['tile_bytes']==c[case]['tile_bytes']
            assert sum(d[4] for d in b[case]['dma'])==sum(d[4] for d in c[case]['dma']),case
        for label,ends in {'30-40':['1825','1827','1862','2110','2319'],'55':['3320','3338'],
                           '13.94':['849'],'second':['855'],'26':['1583','1588'],'23-25':['1470','-1470'],
                           '45-50':['2873','2910'],'early':['851','1585']}.items():
            keys=[k for k in b if k.rsplit('-',2)[0] in ends]
            if not keys:continue
            h=sums[kind+'/'+label]=dict(before=partition([b[k] for k in keys]),after=partition([c[k] for k in keys]))
            h['changes']=dict(Counter(str(b[k]['vb'])+'->'+str(c[k]['vb']) for k in keys))
            h['earlier_by_246']=sum(c[k]['vb']<b[k]['vb'] and c[k]['line']<=246 for k in keys)
            for k in ('before','after'):
                rows=b if k=='before' else c
                h[k]['over45']=sum(rows[i]['ack_interval_ms']>45 for i in keys)
    return sums

def package(arm):
    from prepare_fps1404 import PRIOR
    assert arm.name=='phase'
    hw=load(REPO/'analysis/nes-hardware1398.json')
    r=dict(edition=1404,archives={},hardware1398=hw['hardware1398'],
           hardware1403=load(REPO/'analysis/nes-hardware1403.json')['hardware1403'],hardware1404=None,
           physical_baseline=hw['focus']['1398'],build=dict(arm=arm.name,board='1404/fit01',baseline=1403,historical_grid=1398),
           test_only=True, verified=load(RTL/'verified.json'),
           scope='Three generations at preset input offsets, CPI2 and a single pass of 65816 service feedback. Main, boundary and phase probes are separate, not a continuous FPS estimate. Edge control is 1401 small with 1398 scheduling.')
    check_board(PRIOR,dict(verified=load(PRIOR/'verified.json')))
    for k in ('sender','follow','depth','memory','backdrop'):r[k]=load(arm/(k+'.json'))
    assert r['depth']==dict(total=226,admit=133,over=93)
    assert r['memory']==dict(debug=76,release=76)
    assert len(r['sender'])==6 and sum(v['blocks'] for v in r['sender'].values())==328
    for slot in (6,7):
        assert r['follow'][str(slot)]['frame']==1+r['follow'][str(slot-5)]['frame']
    evaluate(r,arm)
    from phase_fps1404 import run
    run()
    r['start']=load(OUT/'phase-report.json')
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
    guide=(REPO/'docs/nes-fps1404.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    # The historical grid keeps 1398. Compare the active links and archives to 1403.
    installed=load(REPO/'analysis/nes-fps1403.json')
    for info in installed['archives'].values():
        assert info['changed']==['firmware.stm'] and info['images']==27
    finish(r,arm,RTL,out,guide,installed,OUT.parent/'nes-window1380',OUT.parent/'nes-window1403',prior_board=PRIOR)
    for mode,info in r['archives'].items():
        assert info['zip']==f"NES-{r['edition']}-{mode.upper()}-SD-ROOT.zip"

    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1404.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1])
