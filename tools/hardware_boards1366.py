# SPDX-License-Identifier: MIT
"""Compare physical debug runs, separating the first receipt from subsequent gaps."""
from pathlib import Path
from zipfile import ZipFile
from statistics import mean
from collections import defaultdict
import json,sys
from report_galaga1302 import physical
from audit_boards1318 import PROBES,REPORT,sha

def summarize(x,i):
    d=x['detail']
    p=d['peaks']
    assert x['rom_crc32']=='0602f982' and x['board']=='a7'
    assert x['run_ms']==60000 and x['rt']==1 and x['stop'] and x['menu_prepared']
    assert d['failed']==0 and 59900<=d['last_ack_ms']<=60000 and not d['switch_truncated']
    assert d['runtime']['result']==1 and d['runtime']['receiver_error']==x['rx']
    assert d['frames']==x['frames']==sum(b['frames'] for b in d['bins'])
    assert len(p)==12 and p[0]['first'] and all(not b['first'] for b in p[1:])
    assert len(d['switch'])==d['bins'][3]['frames']
    gaps=[r['gap_ms'] for r in d['switch'][1:]]
    return dict(build=x['edition'],run=i,frames=x['frames'],fps=x['fps'],generation=x['generation'],
                last_ack_ms=d['last_ack_ms'],display_span_ms=x['display_transition_span_ms'],
                deadline=x['rt'],partial=d['partial'],rx_at_stop=x['rx'],failed_transfers=d['failed'],
                stop=x['stop'],menu_prepared=x['menu_prepared'],first=p[0],peak_ms=max(b['gap_ms'] for b in p),
                peak_5_60_ms=max(b['gap_ms'] for b in p[1:]),peak_15_20=p[3],
                bins=[dict(start_s=b['start_s'],frames=b['frames'],peak_ms=q['gap_ms'],
                           obj=b['obj'],e1_bytes=b['e1_bytes'],tile_bytes=b['tile_bytes']) for q,b in zip(p,d['bins'])],
                gaps_15_20_ge50=sum(g>=50 for g in gaps),gaps_15_20_ge60=sum(g>=60 for g in gaps),
                generation_497=next(v for v in d['switch'] if v['generation']==497),
                spi_bytes=sum(v['bytes'] for v in d['transfers'].values()),
                phase_ms_per_display={k:round(v['total_ms']/x['frames'],4) for k,v in d['phases'].items()})

def grouped(rows):
    return dict(displays=sum(x['frames'] for x in rows),fps=round(sum(x['frames'] for x in rows)/180,5),
                mean_first_ms=round(mean(x['first']['gap_ms'] for x in rows),4),
                mean_wire_ms=round(mean(x['first']['seal_entry_to_wire_done_ms'] for x in rows),4),
                mean_post_wire_ms=round(mean(x['first']['wire_done_to_ack_ms'] for x in rows),4),
                mean_spi_bytes=round(mean(x['spi_bytes'] for x in rows),2),
                gaps_15_20_ge50=sum(x['gaps_15_20_ge50'] for x in rows),
                gaps_15_20_ge60=sum(x['gaps_15_20_ge60'] for x in rows),
                frames_per_bin=[sum(x['bins'][i]['frames'] for x in rows) for i in range(12)])

def compare(old,new):
    # Equal weight per workload and per run. Do not treat sizes as a scene ID.
    def select(x):
        strata=defaultdict(list)
        for row in x['detail']['switch'][1:]:
            strata[row['e1_bytes'],row['tile_bytes']].append(row)
        return strata
    groups=list(map(select,old+new))
    common=set.intersection(*({(k,row['generation']) for k,rows in g.items() for row in rows} for g in groups))
    keys=sorted(set.intersection(*(set(g) for g in groups)))
    assert keys
    result=dict(common_sizes=len(keys),also_same_generation=len(common),keys_sha256=sha(json.dumps(keys).encode()))
    for name,part in [('1310',groups[:3]),('1365',groups[3:])]:
        result[name]={q:round(mean(mean(r[q] for r in g[k]) for g in part for k in keys),4)
                      for q in ('gap_ms','ack_to_commit_ms','commit_to_seal_ms','seal_to_ack_ms','d0_calls','e8_calls')}
    return result

def history():
    versions={}
    for n in range(1310,1366):
        folder=PROBES/f'nes-window{n}'/'handoff'
        pair={}
        for mode in ('DEBUG','RELEASE'):
            z=folder/f'NES-{n}-{mode}-SD-ROOT.zip'
            if not z.exists():continue
            with ZipFile(z) as f:
                path='sd2snes/nes-'+('nr0' if n<1365 else 'mn4')+'.bi3'
                pair[mode]=sha(f.read(path))
        if pair:
            assert len(pair)==2 and pair['DEBUG']==pair['RELEASE']
            versions[n]=pair['DEBUG']
    return {h:[n for n,v in versions.items() if v==h] for h in sorted(set(versions.values()))}

def main(path):
    baseline=json.loads((REPORT/'nes-hardware1310.json').read_bytes())
    src=PROBES/'nes-window1310/physical01/measurements.json'
    prior=[x for x in json.loads(src.read_bytes())['runs'] if x['edition']==1310]
    suffix=['',' (1)',' (2)']
    current=[physical(path,1365,s) for s in suffix]
    old=[summarize(x,i) for i,x in enumerate(prior,1)]
    new=[summarize(x,i) for i,x in enumerate(current,1)]
    assert len(old)==3 and len(new)==3
    for row,ref in zip(old,[v for v in baseline['runs'] if v['build']==1310]):
        assert (row['frames'],row['peak_ms'],row['spi_bytes'])==(ref['displayed'],ref['peak_gap_ms'],ref['spi_bytes'])
    for row,s in zip(new,suffix):
        row['inputs']={kind:sha((path/('nes-'+kind+'-debug1365'+s+ext)).read_bytes())
                       for kind,ext in [('game-last','.txt'),('progress','.txt'),('frame','.bin'),('stop','.bin')]}
    assert len({r['inputs']['frame'] for r in new})==3
    result=dict(scope='Galaga (J) [p1], physical 60s no input. FPS [0-60,1-30,30-60]. First includes startup. Only one peak per bin. Detailed intervals inside 15-20s exclude its first ACK.',baseline_sha256=sha(src.read_bytes()),
                runs=old+new,groups={1310:grouped(old),1365:grouped(new)},
                equal_weight_by_e1_and_tile_bytes=compare(prior,current),archive_image_groups=history())
    for k in ('groups','equal_weight_by_e1_and_tile_bytes','archive_image_groups'):print(k,result[k])
    (REPORT/'nes-hardware1365.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else Path.home()/'Downloads')
