# SPDX-License-Identifier: MIT
"""Separate the two transmitter controls, D2 timing and variable-length grouping.
All offsets are relative to the preceding SEAL. Each row uses the same
input fixture and mode on both sides, with one pass of credit feedback.
"""
from statistics import mean
import json
from prepare_fps1403 import OUT
from test_fps1403 import LATE

matrix = ('1825/15000 1827/12000 1862/27500 1862/28650 1862/28900 2110/26000 '
          '2110/26500 2319/37320 3320/19000 3320/27000 3320/29000 3338/20000 '
          '3338/26000 2910/8000').split()
surround = [f'{i}/26000' for i in LATE] + ['3339/30000']


def read(path):
    return json.loads(path.read_bytes())


def case(pair, mode):
    return pair.replace('/', '-') + '-' + mode


def measured(name, key):
    root = OUT
    if name == '1402':
        root, name = OUT.parent/'nes-window1402', 'orderservefast'
    row = read(root/'timing'/name/key/'row.json')
    c = read(root/'credit'/name/key/'result.json')
    first = row['tiles'][0]
    tail = [x for x in c['dma'] if x[0] >= c['seal_head']]
    breaks = [b[0]-a[1] for a,b in zip(tail,tail[1:])]
    assert tail and min(breaks, default=0)>=0
    total = sum(x[4] for x in c['dma'])
    residual = sum(x[4] for x in tail)
    assert total == c['preseal'] + residual
    interval = c['ack_interval_ms']
    rr = row['input']
    return dict(d1_us=rr['d1_us'], first_d1_us=rr['first_d1_after_offer_us'],
                d0=rr['d0_between'], d0_us=rr['d0_us'], rx_us=rr['d1_to_confirm_us'],
                commit_us=row['commit_us'], tile_bytes=row['tile_bytes'], groups=len(row['tiles']),
                ready_first_us=round((first['first']-first['ready'])/22,4),
                tile_return_ms=c['tile_return_ms'][-1], e8=c['e8'], e0=c['e0'],
                queue_seal_ms=c['seal_head'], preseal=c['preseal'], dma_bytes=total, residual=residual,
                to_dma_ms=round(tail[0][0]-c['seal_head'],5),
                dma_ms=round(sum(x[1]-x[0] for x in tail),5),
                between_ms=round(sum(breaks),5), long_breaks=sum(b>10 for b in breaks),
                post_ms=round(interval-c['seal_head'],5), ack_ms=interval,
                vb=c['vb'], line=c['line'], over45=int(interval>45), after246=int(c['line']>246))


def reduce_rows(rows):
    return dict(count=len(rows), **{
        k:(sum if k in ('over45','after246','vb','long_breaks') else mean)(x[k] for x in rows)
        for k in rows[0]
    })


def summarize(sets, cases):
    keys=[case(x,m) for x in cases for m in ('debug','release')]
    grid={k:{name:measured(name,k) for name in sets} for k in keys}
    for k,d in grid.items():
        for field in ('tile_bytes','dma_bytes','d1_us'):
            assert len({r[field] for r in d.values()})==1,(k,field)
    summary={name:reduce_rows([d[name] for d in grid.values()]) for name in sets}
    return dict(summary=summary, cases=grid)


def comparison(selected):
    from package_fps1403 import pairs,edge,sweep
    results={}
    for k in matrix:
        for mode in ('debug','release'):
            key=case(k,mode)
            assert measured('1402',key)==measured('both',key),key
    results['control_matched']=2*len(matrix)
    results['factorial']=summarize(['plain','sort','early','both'],matrix)
    for name,ids in (('middle',[1825,1827,1862,2110,2319]),('late',[3320,3338]),
                     ('adjacent',[2873,2910]),('early',[849])):
        grid=[k for k in pairs+edge+sweep if int(k.split('/')[0]) in ids]
        results[name]=summarize(['1402','paced',selected],grid)
    results['surround']=summarize(['both',selected],surround)
    results['mixed']=summarize(['plain','sort','early','both',selected],surround[:5])
    results['floor']=summarize(['paced','verifygap'],
        '1862/28900 2110/26500 2110/26750 2319/37320 3320/30000 3338/26000'.split())
    for k in results['surround']['cases']:
        assert read(OUT/'timing'/selected/k/'receipt.json')['semantic_baseline']
    results['notes']=[
        'The first E8 offset is from the initial, not feedback-adjusted, producer trace.',
        'Times from queue-head SEAL, not a hardware SEAL-accept timestamp. Breaks >10 ms are a proxy.',
        'Surround uses sampled emulator scenes at stride two. There is no exact hardware frame identity.',
        'The groups overlap. Do not sum across them or convert these phase probes into game FPS.'
    ]
    return results


if __name__=='__main__':
    import sys
    results=comparison(sys.argv[1])
    for k,d in results.items():
        if not isinstance(d,dict): continue
        for name,s in d['summary'].items():
            print(k,name,s['count'],s['vb'],s['over45'],s['after246'],round(s['ack_ms'],4))
