# SPDX-License-Identifier: MIT
"""Re-run the paired load/menu/STOP and independent map/pixel regressions."""
import sys,json
from unittest.mock import patch
from stage_nes_slots1310 import ROOT,link,prev
import check_galaga1309 as prior
import edge_galaga1309 as edge
import cold_galaga1309 as cold
import decode_cart1155 as decoder

def compare(trial):
    for name in ('pixels','switch'):
        new,old=[json.loads((base/(name+'.json')).read_bytes()) for base in (ROOT/trial,prev.ROOT/'rows04')]
        if name=='switch':
            for key,row in new.items():
                for i,x in enumerate(row['candidate'][:2]):
                    y=old[key]['candidate'][i]
                    assert x['payload']==y['payload']==4096 and x['frame']==y['frame']
                    assert (y['packets']-x['packets'])*21==y['wire']-x['wire']>0
                    y.update(x)
        assert new==old

def check(trial,reuse=False):
    main=prior.spi.main
    with patch.object(prior,'compare',compare),patch.object(prior,'ROOT',ROOT),patch.object(prior,'link',link),patch.object(prior.spi,'main',lambda t:main(t,fold=True)):
        prior.run(trial,reuse)
    path=ROOT/trial/'checks.json'
    d=json.loads(path.read_bytes())
    d['edition']=1310
    path.write_text(json.dumps(d,indent=2))
    print('PASS 1310 checks')

def boundaries(trial):
    with patch.object(edge,'link',link),patch.object(edge,'ROOT',ROOT),patch.object(edge,'scenes',scenes):
        edge.replay(trial)
    a=edge.layout()
    peaks=decoder.peaks1309
    with patch.object(cold,'link',link),patch.object(decoder,'peaks1309',lambda data,ms:peaks(data,ms,1310)):
        cold.verify(trial,a,None)
    data=json.loads((ROOT/trial/'edge.json').read_bytes())
    old=json.loads((prev.ROOT/'rows04/edge.json').read_bytes())
    for k,row in data.items():
        for mode in ('debug','release'):
            before=old[k][mode]
            after=row[mode]
            assert after['payload']==before['payload'] and after['peak_warm']==before['peak_warm']
            assert after['wire']<before['wire']
    print('PASS 1310 edges')
def scenes():
    with patch.object(edge,'ROOT',prev.ROOT):
        yield from original()
original=edge.scenes

if __name__=='__main__':
    if sys.argv[2:] == ['--edges']:boundaries(sys.argv[1])
    else:check(sys.argv[1],sys.argv[2:]==['--reuse'])
