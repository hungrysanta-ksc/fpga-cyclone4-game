# SPDX-License-Identifier: MIT
"""Compare identical offered input times. Separate ARM and service-feedback runs."""
from prepare_fps1406 import OUT,PREVIOUS,LAST05
from statistics import mean
import json,sys

def read(f):
    return json.loads(f.read_bytes())

def case(trial,key,mode,verify=False):
    tag=key.replace('/','-')+'-'+mode
    root=OUT
    if trial=='prior' and key.startswith(('2012/','2014/')):root=LAST05
    elif trial=='prior':
        root,trial=PREVIOUS.parent,PREVIOUS.name
    directory=root/'timing'/trial/tag
    x=read(directory/'row.json')
    c=read(root/'credit'/trial/tag/'result.json')
    post=[d for d in c['dma'] if d[0]>=c['seal_head']]
    ms=sum(d[1]-d[0] for d in post)
    assert sum(d[4] for d in c['dma'])==c['preseal']+sum(d[4] for d in post)
    row=dict(vb=c['vb'],line=c['line'],pre=c['preseal'],post=sum(d[4] for d in post),tiles=x['tile_bytes'],
        wire=x['wire'],e9=len(x['e9_us']),last_e9=x['e9_us'][-1]/1000,producer=x['producer_ms'],
        ready=x['e9_us'][0]/1000+x['producer_ms'],returned=c['tile_return_ms'][-1],seal=c['seal_head'],
        first=post[0][0]-c['seal_head'],dma=ms,between=post[-1][1]-post[0][0]-ms,
        last=post[-1][1],wait=c['ack_interval_ms']-c['seal_head']-ms,ack=c['ack_interval_ms'])
    if verify:
        receipt=read(directory/'receipt.json')
        assert receipt['semantic_baseline']
        row['digest']=receipt['semantic']
    return {k:round(v,5) if isinstance(v,float) else v for k,v in row.items()}

def analyze(arm,keys,verify=True):
    grid={}
    for key in dict.fromkeys(keys):
        for mode in ('debug','release'):
            a=case('prior',key,mode)
            b=case(arm.name,key,mode,verify)
            assert a['tiles']==b['tiles'] and a['pre']+a['post']==b['pre']+b['post'],(key,a,b)
            grid[key+'-'+mode]=a,b
    groups={'all':list(grid),'first':[k for k in grid if k.startswith('849/')],
            'next':[k for k in grid if k.startswith('851/')],
            'alternative':[k for k in grid if k.startswith('855/')],
            'middle':[k for k in grid if k.startswith(('2012/','2014/'))],
            'late':[k for k in grid if k.startswith(('3320/','3338/'))]}
    result={'cases':grid,'faster':[],'slower':[]}
    for k,(a,b) in grid.items():
        if a['vb']!=b['vb']:result['faster' if b['vb']<a['vb'] else 'slower'].append(k)
    for label,ks in groups.items():
        pair=[]
        for i in range(2):
            rows=[grid[k][i] for k in ks]
            v={field:round(mean(q[field] for q in rows),5) for field in rows[0] if field not in ('digest','line')}
            pair.append(dict(v,count=len(ks),vb_total=sum(q['vb'] for q in rows),after246=sum(q['line']>246 for q in rows)))
        result[label]=pair
    return result

if __name__=='__main__':
    from package_fps1406 import pairs,edge,sweep
    r=analyze(OUT/sys.argv[1],pairs+edge+sweep,'--pending' not in sys.argv)
    print(r['faster'],r['slower'])
    for k in ['all','first','next','alternative','middle','late']:
        print(k,[(v['vb_total'],v['after246'],v['ready'],v['returned'],v['pre'],v['wait'],v['ack']) for v in r[k]])
