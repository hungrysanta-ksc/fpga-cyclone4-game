# SPDX-License-Identifier: MIT
"""Run the established timers, fault tests and scanline reconstructions."""
from verify_fps1380 import verify,check_fps1368,ref,inspect
from check_fps1411 import BASE,OUT,ARM,sys,json
from zipfile import ZipFile
from test_fps1398 import state
from unittest.mock import patch

def frames(root,mode):
    result={}
    for k in ('u844','u849','u851','u855','u1579','u1583','u1585','u1588'):
        folder=OUT.parent
        if k in ('u844','u849'):
            src=folder/'nes-window1373/trial01/wide1'
        else:
            src=folder/('nes-window1393' if k in ('u1579','u1583') else 'nes-window1398')/'bus/wide1'
        parts=ref.fields(k,OUT=src,edition=1117)
        pixels=bytes(int(v,16) for _,_,y,x,v in map(bytes.split,(src/(k+'-pins.txt')).read_bytes().splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        image=bytearray(ref.rom('kuro').read_bytes()[16+2**19:]*2)
        image[:4096]=state(k)[784:4880]
        r=ref.execute(root,mode,'kuro',parts,CARTS=ref.CARTS,GAMES=ref.GAMES,inspect_frame=inspect({'kuro':pixels},image,explicit_alt=True))
        assert r['valid'] and len(pixels)==r['reconstructed_pixels']==57344 and r['reconstructed_mismatches']==0,(k,r)
        print('PASS pins',k,mode,r['reconstructed_pixels'],flush=True)
        result[k]=r
    (root/('pins-'+mode+'.json')).write_text(json.dumps(result,indent=2))

if __name__=='__main__':
    with ZipFile(BASE/'handoff/NES-1410-DEBUG-SD-ROOT.zip') as z:
        names=list(json.loads(z.read('manifest.json'))['files'])
    with patch.dict(check_fps1368.prior,installed_images=names):
        for task in sys.argv[1:]:
            if task=='frames':
                for mode in ('debug','release'):frames(ARM,mode)
            else:
                assert task in ('checks','pixels','cross','loan')
                verify(ARM,task,1411,BASE/'arm01')
