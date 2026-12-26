# SPDX-License-Identifier: MIT
"""Fixed map offers and bank returns. Compare linked ARM and service feedback."""
from prepare_fps1407 import OUT,LAST06,sys
from grid_fps1407 import keys,boundary,phases,stress
from results_fps1406 import summarize
from compare_fps1406 import case,read
import compare_fps1406 as grid
from statistics import mean
from unittest.mock import patch
import json

focus=['849/14500','849/15000','851/151000','855/151000','1585/133000','1583/26000','2012/14000','3338/7000']
modes=('debug','release')

def match(a,b):
    assert a['digest']==b['digest']
    assert a['tiles']==b['tiles'] and a['pre']+a['post']==b['pre']+b['post']

def summary(rows):
    return dict(count=len(rows),vb=sum(x['vb'] for x in rows),
                after246=sum(x['line']>246 for x in rows),
                **{k:round(mean(x[k] for x in rows),5) for k in
                   ('ready','returned','seal','pre','post','wait','ack')})

def point(label,k,m):
    with patch.object(grid,'OUT',LAST06 if label=='pages' else OUT):
        return case(label,k,m,True)

def compare(name):
    runs={}
    for m in modes:
        for k in dict.fromkeys(keys+boundary):
            a,b=point('pages',k,m),point(name,k,m)
            match(a,b)
            runs[k+'-'+m]=[a,b]
    results={'cases':runs}
    for lab,sel in [('main',keys),('boundary',boundary),('first',[k for k in keys if k.startswith('849/')]),
                    ('second',['851/151000','851/0']),('alternate',['855/151000','855/0']),
                    ('middle',[k for k in keys if k.startswith(('2012/','2014/'))])]:
        results[lab]=[summary([runs[k+'-'+m][i] for k in sel for m in modes]) for i in (0,1)]
    for n,s in [('faster',1),('slower',-1)]:
        results[n]=[k for k,(a,b) in runs.items() if (a['vb']-b['vb'])*s>0]
    return results

def observe(trials):
    slots={n:read(OUT/n/'slots.json') for n in trials}
    detail={}
    for key in focus:
        detail[key]={}
        base=slots['control'][key]
        for n in trials:
            q=slots[n][key]
            assert all(q[k]==base[k] for k in ('dirty','zero','writes','hits','keys')),(key,n)
            row=point(n,key,'debug')
            match(point('pages',key,'debug'),row)
            detail[key][n]={**q,**row}
    return detail

def five(name):
    profiles={}
    series={}
    for end in phases:
        for us in (5100,5600,8000):
            if us==8000 and end not in stress:continue
            tag=f'{end}-{us}'
            profiles[tag]={}
            for n,m in [('pages','debug'),('prior' if us==8000 else 'pages','release'),('control','debug'),('reuse','debug'),(name,'debug'),(name,'release')]:
                root=LAST06 if n=='pages' else OUT
                data=read(root/f'chain/{n}/{m}-{tag}/sequence.json')
                if n=='pages' and m=='debug':base=data
                assert len(data['identity'])==7 and data['identity']==base['identity']
                assert data['inputs']==base['inputs']
                rows=data['feedback']
                assert [v['g'] for v in rows]==list(range(3,8))
                for v,ref in zip(rows,base['feedback'],strict=True):
                    assert v['pre']+v['post']==ref['pre']+ref['post']==sum(d[4] for d in v['dma'])
                    assert v['seal_wire']-.001<=v['seal']<v['publish']<v['ack']
                    assert v['dma'][-1][1]<v['publish']
                    for tile,ret in zip(v['tiles'],v['returns'],strict=True):
                        assert tile['ready']<=tile['submit']<=ret
                label=n if m=='debug' else ('previous_release' if n!=name else m)
                profiles[tag][label]=summarize(rows)
                if tag=='3343-5100':series[label]=rows
    def collect(extra):
        items=[v for k,v in profiles.items() if k.endswith('-8000')==extra]
        return {label:{f:round(sum(d[label][f] for d in items),5) for f in item}
                for label,item in items[0].items()}
    return dict(profiles=profiles,example=series,regular=collect(False),stress=collect(True))

if __name__=='__main__':
    name=sys.argv[1]
    trials=list(dict.fromkeys(['control','reuse','plain','lazy','early','single',name]))
    out=dict(selected=name,slots=observe(trials),summary=compare(name),late=five(name))
    out['alternatives']={}
    for n in ('plain','lazy','early','single'):
        v=compare(n)
        out['alternatives'][n]={k:x for k,x in v.items() if k!='cases'}
    out['resident']=read(OUT/'collision.json')
    assert all(r==out['resident']['pages'] for r in out['resident'].values())
    print(out['summary']['main'],out['summary']['boundary'])
    print(out['summary']['faster'],out['summary']['slower'])
    for group in ('regular','stress'):print(group,out['late'][group])
    (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
