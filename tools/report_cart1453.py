# SPDX-License-Identifier: MIT
"""Compare linked 1452/1453 results. Never use an instruction count as FPS."""
import json
from prepare_cart1453 import OUT, MODES


def read(stem):
    return json.loads((OUT/(stem+'.json')).read_bytes())


def compare(a,b):
    for k in ('frames','pixels_sha256','traffic','warm_map_bytes'):
        assert a[k]==b[k],k
    cost=[sum(r['arm_instructions'][2:]) for r in (a,b)]
    assert 0<cost[1]<cost[0]
    return dict(frames=b['frames'],warm_instructions=cost,warm_map_bytes=b['warm_map_bytes'],
                pixels_sha256=b['pixels_sha256'],tiles=[v['tiles'] for v in b['traffic']])


def town():
    out={}
    for d in ('up','left'):
        pins=read('town/'+d+'-source')
        assert pins and all(x['pixels']==256*224 and x['differences']==0
                            and x['mesen_colors']==x['colors'] for x in pins)
        a,b=(read('town/'+v+'-'+d) for v in ('base','candidate'))
        assert a.keys()==b.keys()
        out[d]=dict(pin_frames=[x['frame'] for x in pins],
                    samples={k:compare(a[k],b[k]) for k in b})
    a,b=(read('town/'+v+'-stride') for v in ('base','candidate'))
    assert len(a)==6 and a.keys()==b.keys()
    out['stride']={}
    for k in b:
        assert a[k]['sequence']==b[k]['sequence']
        out['stride'][k]=dict(sequence=b[k]['sequence'],
                              modes={m:compare(a[k][m],b[k][m]) for m in MODES})
    a,b=(read('town/'+v+'-folded') for v in ('base','candidate'))
    assert len({v['pixels_sha256'] for t in (a,b) for v in t.values()})==1
    out['folded']={k:v['warm_map_bytes'] for k,v in b.items()}
    q=read('town/candidate-dirty')
    for m in MODES:
        assert q[m+'-all']['sha']==q[m+'-page']['sha']
        assert q[m+'-page']['tiles']==[179,179,1,24,24,1,24,24]
    out['dirty']=q
    sparse=read('sparse')
    assert sparse['column']==sparse['candidate']
    out['sparse']=sparse['candidate']
    return out


def shakes():
    out={'phases':read('hit/phases')}
    assert len(out['phases']['starts'])==6
    for tag,count in (('',18),('flat-',8),('extended-',11),('guard-',4)):
        scenario={}
        for build in ('column','candidate'):
            d=read('hit/'+tag+build+'-debug')
            assert d==read('hit/'+tag+build+'-release')
            r=d['report']
            assert r['frames']==count==len(d['events'])
            item={k:d[k] for k in ('initial','split','hdma_only')}
            if build=='candidate':
                assert all(l==[0,0] for v in item.values() for l in v)
                assert r['pixels_sha256']==scenario['column']['pixels_sha256']
            if tag=='guard-':
                assert all(h==0 for h,v in d['guard_rows'])
                item['guard_rows']=d['guard_rows']
            else:
                assert len(d['nmi'])==count
                item['nmi']=d['nmi']
            item.update(warm_E1=sum(t[3] for t in r['trace'][2:]),warm_map=r['warm_map_bytes'],
                        pixels_sha256=r['pixels_sha256'])
            scenario[build]=item
        out[tag.rstrip('-') or 'primary']=scenario
    assert out['flat']['candidate']['warm_map']==0
    wrap=read('folded-wrap')
    assert wrap['debug']==wrap['release'] and wrap['debug']['frames']==25
    out['blank_row_wrap_and_nonblank_control']=wrap['debug']
    old=read('prior')
    assert old['column']['report']['pixels_sha256']==old['candidate']['report']['pixels_sha256']
    out['outgoing']=old['candidate']['report']['pixels_sha256']
    return out


def receiver(base,new,count,digest):
    a,b=(read('receiver/'+name+'/result') for name in (base,new))
    assert a['program']==b['program'] and a['digest']==b['digest']==digest
    assert a['pixels_checked']==b['pixels_checked']==count*256*224
    assert [f['rgb_sha256'] for f in a['frames']]==[f['rgb_sha256'] for f in b['frames']]
    assert b['debug_release_same_feed'] and b['stale_132_133_mismatches']==[0]*count
    return dict(program=b['program'],pixels_checked=b['pixels_checked'],scope=b['scope'],
                injection=b['injection'],packets=[a['packets'],b['packets']],
                hdma_write_bytes=[a['hdma_write_bytes'],b['hdma_write_bytes']],
                stale_pixels=[a['stale_132_133_mismatches'],b['stale_132_133_mismatches']])


def verify():
    result=dict(town=town(),battle=shakes(),lag={})
    for tag,x,y,n in [('primary','beta03','candidate03',18),('flat','flatbeta02','flatcandidate02',8)]:
        scene=result['battle'][tag]
        scene['receiver']=receiver(x,y,n,scene['candidate']['pixels_sha256'])
    for prefix in ('','ladder-','reentry-','mixed-'):
        d=read('lag-tests/equivalent-column-vs-'+prefix+'candidate-comparison')
        assert d['profile']=='candidate' and d['versions']['candidate']==d['versions']['second']
        result['lag'][prefix or 'directed']={k:d[k] for k in ('line_checks','pin_frames','guards')}
    return result


if __name__=='__main__':
    verify()
    print('PASS')
