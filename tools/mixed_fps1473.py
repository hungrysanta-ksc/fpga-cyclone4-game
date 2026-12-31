# SPDX-License-Identifier: MIT
"""Synthetic negative and positive raw folds on an independently sampled map."""
from check_fps1473 import q,run,rom,OUT,BASE,OLD,fold
from check_review1468 import packet
from plan_cart1106 import blocks
from unittest.mock import patch
from copy import deepcopy
import sys,json


def sample():
    p=q.fields('fire2220',OUT=BASE,edition=1338)
    pattern=rom(0x680b27f3).read_bytes()[16+524288:]
    bits=(OLD/'2220/prior/fire14-pins.txt').read_bytes().splitlines()
    pix=bytes(int(v,16) for _,_,y,x,v in map(bytes.split,bits) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pix)==57344 and len(p[0])==924 and not p[2] and not p[3]
    return p,pattern,pix


def directed(frame,lines,flat):
    p,pattern,pix=deepcopy(frame)
    expected=bytearray(pix)
    for i,y in enumerate(lines):
        p[4][y]=(1<<49)|(i<<50)
        row=bytearray([p[5][0]])*256
        if i not in flat:row[(i+1)*59%256]^=1
        expected[256*y:256*(y+1)]=row
        p[7].extend(row)
    # A real split with a matching tag, including the destination anchor.
    for x in (0,15,31):
        pos=33*77+x
        p[3].append(((p[0][(p[1][77]>>3)*33+x]&16383)<<19)|(pos<<6)|((p[1][77]&7)*9))
    return p,pattern,expected


def test(keys):
    ids=json.loads((OUT/'trial/selectors.json').read_bytes())
    frame=sample()
    frames=[directed(frame,(0,21,115),[1])]
    if keys==['guard']:
        frames.extend([directed(frame,(0,21,115),[]),directed(frame,(0,21,115),[0,1,2]),
                       directed(frame,(0,21,115),[0,2]),directed(frame,(0,21,115,133,156),[0,1,2])])
        keys=['142']
    for key in keys:
        chip=int(key)
        enc=packet if ids[key] in ('v4c','jbr','m5a','x5u','m12') else blocks
        sizes=[]
        def render(parts,bank,scroll,oam,count):
            sizes.append(len(scroll))
            return fold(parts,bank,scroll,oam,count)
        with patch.object(q.b,'fold',render),patch.object(q.c.video,'blocks',enc):
            r,tx,cost=run(OUT/'trial','release',frames,chip)
        print(key,ids[key],sizes,r['pixels_sha256'],flush=True)
        assert sizes[0]==1754
        if len(sizes)>1:assert sizes[1]==3418 and sizes[2]<=1121 and sizes[3:]==[1562,3418]
        d=OUT/'mixed'
        d.mkdir(exist_ok=True)
        (d/(key+('-guard' if len(sizes)>1 else '')+'.json')).write_text(json.dumps(
            dict(image=ids[key],lengths=sizes,output=r['pixels_sha256'])))


if __name__=='__main__':test(sys.argv[1:])
