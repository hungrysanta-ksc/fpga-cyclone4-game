# SPDX-License-Identifier: MIT
"""Require identical old/new game output, ARM packet plans and fixed-tile 65816 ACK."""
from prepare_boards1365 import OUT,BASE,M,N,TREE
from test_boards1365 import CASES,mm,OLD,rom,GAMES,CARTS
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans
from picture_boards1364 import ack
from package_boards1311 import passed,sha
import package_boards1322 as ref
import sys,json

def prior(key):
    return OLD if key=='galaga' else ref.sample if key=='wood' else ref.play

def check_pins(root,key):
    name=key+'-pins.txt'
    data=(root/name).read_bytes()
    old=(prior(key)/name).read_bytes()
    # The 1322 wood fixture was exported with LF and an unpadded first column.
    if key=='wood':
        assert b''.join(row.lstrip(b' ')+b'\n' for row in data.splitlines())==old
    else:
        assert data==old,key
    return data

def compare(arm,root,key):
    game=mm.game(key)
    old=prior(key)
    name,crc=GAMES[game]
    chip=CARTS[name][0]
    ed=1303 if key=='galaga' else 1322
    data=check_pins(root,key)
    parts=fields(key,OUT=root,edition=1322)
    assert parts==fields(key,OUT=old,edition=ed)
    capture=passed(root,'replay-1322-'+key,'replay normal=')
    assert capture.endswith('valid=1')
    result=dict(capture=capture,pin_sha256=sha(data),identical_pins=True,identical_fields=True,ack={})
    if key=='galaga':
        pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,data.splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        assert len(pixels)==57344
        plans={}
        for mode in ('debug','release'):
            delta=[]
            hook=inspect_plans({key:pixels},rom(key).read_bytes()[-8192:],explicit_alt=True,differences=delta)
            plans[mode]=execute(arm,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
            assert not delta and plans[mode]['valid'] and plans[mode]['reconstructed_mismatches']==0
        assert plans['debug']==plans['release']
        result['picture']=dict(pixels=len(pixels),arm=plans)
    else:
        result['picture']=ref.picture(arm,root,key)
    for mode in ('debug','release'):
        d=root/'cpu'/key
        a=ack(BASE,N if key=='galaga' else M,old,key,ed,d/(mode+'-old'),mode,chip)
        b=ack(arm,root/TREE,root,key,1322,d/(mode+'-new'),mode,chip)
        result['ack'][mode]=dict(old=a,new=b)
        assert a==b,(key,mode,a,b)
    (arm/(key+'-picture.json')).write_text(json.dumps(result,indent=2))
    print('PASS',key,flush=True)

if __name__=='__main__':
    for key in sys.argv[3:] or CASES:compare(OUT/sys.argv[1],OUT/sys.argv[2],key)
