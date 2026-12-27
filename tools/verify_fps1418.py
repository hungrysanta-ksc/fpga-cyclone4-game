# SPDX-License-Identifier: MIT
from unittest.mock import patch
import verify_fps1417 as v
from prepare_fps1418 import OUT,ARM,RTL,OLD,TREE,BASE
from replay_fps1418 import root
import json
from image_cart1413 import image
import image_cart1413 as images

def verify():
    result={}
    with patch.object(v,'profile',root),patch.object(v.prev,'RTL',RTL):
        for test in ('pins','pixels','guards','resume','receipts'):
            k,r=v.other((test,ARM.name))
            print('PASS',k,flush=True)
            result[k]=r
        for scene in ('entry','wipe','eight','walk','late'):
            frames=v.scenes(scene)
            before=list(v.run(BASE,frames))
            for mode in ('debug','release'):
                now=list(v.run(ARM,frames,mode=mode))
                for (a,_),(b,_) in zip(before,now,strict=True):
                    assert v.prev.decode(a)==v.prev.decode(b)
                    assert v.oam(a)==v.oam(b)
                    assert all(1<=q[3]<=16 for q in b if q[0]==233)
                v.visible(scene,now)
                if mode=='debug':first=now
                else:assert [a for a,_ in first]==[b for b,_ in now]
                result[scene+'-'+mode]=[v.stats(*r) for r in now][2:]
            result[scene+'-credit']=[v.stats(*r) for r in before][2:]
            print('PASS',scene,flush=True)
    (OUT/'evidence.json').write_text(json.dumps(result,indent=2))

if __name__=='__main__':
    import sys
    if sys.argv[1:]==['image']:
        with patch.object(images,'OUT',OUT),patch.dict(images.TRIALS,{TREE:RTL.name}):
            image(TREE,RTL.name,arm=ARM)
    else:verify()
