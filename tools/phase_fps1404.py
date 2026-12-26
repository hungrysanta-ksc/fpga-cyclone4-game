# SPDX-License-Identifier: MIT
"""Isolate boot phase from steady state. No continuous FPS inferred here."""
from prepare_fps1404 import OUT, PREV, PRIOR, RTL, TREE, NAME, REPO, program
from package_fps1388 import load, sha, paths, timing, passed
from statistics import mean
import json


def board():
    v=load(RTL/'verified.json')
    fit=RTL/'fit'
    assert all(v[k]==n for k,n in timing(fit).items())
    assert v['rbf_sha256']==sha((fit/'board.rbf').read_bytes())
    assert v['image_sha256']==sha((RTL/NAME).read_bytes())
    assert v['LAB']<=963 and v['M9K']<=56 and v['STA_checks']==57 and v['min_slack_ns']>0
    assert paths(fit)==paths(PRIOR/'fit')
    def files(p):
        return {q.relative_to(p):q.read_bytes() for q in p.rglob('*') if q.is_file()}
    old,new=files(PRIOR/TREE),files(RTL/TREE)
    assert old.keys()==new.keys()
    changed=[k for k in old if old[k]!=new[k]]
    assert list(map(str,changed))==['sink-program.hex']
    assert program(bytes.fromhex(old[changed[0]].decode()))==bytes.fromhex(new[changed[0]].decode())
    built=files(fit/'inputs')
    assert changed[0] in built and all(new[k]==v for k,v in built.items())
    guards=[passed(RTL,k,w) for k,w in (
        ('cold-kuro','reset vector'), ('checkpoint','cart SPI'), ('boundary','dual-clock'))]
    guards.append(passed(RTL/'u12','d1','input1380'))
    blocks={k:len(v) for k,v in load(RTL/'u12/d1.json').items()}
    assert blocks==dict(u10=16,u11=19,u12=19)
    return dict(fit_inputs=len(built),changed=str(changed[0]),io_paths=paths(fit),
                guards=guards,blocks=blocks)


def compare():
    old,new=PREV/'credit/fast',OUT/'credit/phase'
    rows={}
    for path in sorted(new.glob('*/result.json')):
        key=path.parent.name
        a,b=load(old/key/'result.json'),load(path)
        prior=load(PREV/'timing/fast'/key/'row.json')
        cur=load(OUT/'timing/phase'/key/'row.json')
        assert prior['payloads']==cur['payloads']
        assert load(OUT/'timing/phase'/key/'receipt.json')['semantic_baseline']
        rows[key]=[a,b]
    assert len(rows)==116
    stats={}
    for group,ids in [('all',None),('30-40',[1825,1827,1862,2110,2319]),
                      ('55',[3320,3338,3339,3341,3343,3345,3347,3351,3353,3355])]:
        subset={k:v for k,v in rows.items() if not ids or int(k.rsplit('-',2)[0]) in ids}
        deltas=[b['ack_interval_ms']-a['ack_interval_ms'] for a,b in subset.values()]
        def part(i):
            records=[r[i] for r in subset.values()]
            return dict(vb=sum(x['vb'] for x in records),
                        mean_ack_ms=round(mean(x['ack_interval_ms'] for x in records),5),
                        after246=sum(x['line']>246 for x in records),
                        max_line=max(x['line'] for x in records),
                        over45=sum(x['ack_interval_ms']>45 for x in records))
        stats[group]=dict(n=len(subset),old=part(0),new=part(1),
                          delta_ms=[round(x,5) for x in [min(deltas),max(deltas)]],
                          changed={k:[a['vb'],b['vb']] for k,(a,b) in subset.items() if a['vb']!=b['vb']})
        assert all(b['vb']<=a['vb'] for a,b in subset.values())
    assert stats['30-40']['n']==26 and stats['55']['n']==40
    return stats


def run():
    report=dict(board=board(),steady=compare(),links=load(OUT/'phase/handshake.json'))
    assert len(report['links'])==10
    boot=[load(OUT/f'boot-{k}.json') for k in (0,3300)]
    extra=[]
    for x,y in zip(*boot,strict=True):
        assert x['skew']==y['skew']
        assert [s[0] for s in y['stamps']]==[1,65,2,3]
        assert y['stamps'][-1][2] in (251,252)
        extra.append(round((y['stamps'][-1][1]-x['stamps'][-1][1])/21477.27,6))
    report.update(boot_extra_ms=extra,first={},
       scope='Same linked 1404 ARM stream on both sinks. Time zero is stage 3. Final is 65816 ACK write, before ARM E0 observation. No absolute startup/FPS claim.')
    for case in ('10-debug','10-release','1583-debug','1583-release'):
        d=load(OUT/'first'/case/'stats.json')
        for a,b in zip(d['original'],d['phase'],strict=True):
            assert a['skew']==b['skew'] and a['init']==b['init']==[2048,2048]
            assert [q[3:] for q in a['dma']]==[q[3:] for q in b['dma']]
            assert b['ready_line'] in (251,252) and b['line']<=246
            assert abs(b['wire_ack']-sum(b[k] for k in
                       ('queue','setup','busy','between','to_visible','tail')))<0.00005
        for name in ('original','phase'):
            rows=d[name]
            assert len(set(r['skew'] for r in rows))==16
            d[name+'_range']={k:[min(r[k] for r in rows),max(r[k] for r in rows)] for k in
                              ('ready_line','wire','head','first','setup','busy','between',
                               'last','pub','line','tail','ack','wire_ack')}
        lo,hi=d['phase_range']['ack']
        assert hi-lo<0.1 and 65<lo<hi<66
        report['first'][case]=d
    (OUT/'phase-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['steady'])
if __name__=='__main__':run()
