# SPDX-License-Identifier: MIT
"""Test first display admission separately from already-running NMI replays."""
import json
import sys
from hashlib import sha256
from prepare_boards1330 import BASE,CORE,OUT
from play_boards1329 import CARTS,GAMES,rom
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans
from package_boards1311 import passed


def cold(arm):
    source=OUT/'arm01'
    report={}
    for key in GAMES:
        pins=(source/(key+'-pins.txt')).read_bytes()
        pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins.splitlines())
                     if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        assert len(pixels)==57344
        parts=fields(key,OUT=source,edition=1330)
        result=dict(reset=passed(source,key,'pin capture PRG='),
                    raster=passed(source,'replay-1330-'+key,'replay normal=0 blank=224 raw=0 clip=0 valid=1'),
                    pin_sha256=sha256(pins).hexdigest())
        for mode in ('debug','release'):
            old=execute(BASE,mode,key,parts,CARTS=CARTS,GAMES=GAMES)
            assert bool(old['valid'])==(key=='yoshi') and old['error']==(0 if key=='yoshi' else 3)
            hook=inspect_plans({key:pixels},rom(key).read_bytes()[131088:],explicit_alt=True)
            new=execute(arm,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
            assert new['valid'] and new['plans'] and new['reconstructed_pixels']==57344
            assert not new['reconstructed_mismatches']
            result[mode]=dict(prior=old,current=new)
        assert result['debug']==result['release']
        report[key]=result
        print('PASS reset',key,flush=True)
    (arm/'cold.json').write_text(json.dumps(report,indent=2))


def generic(arm):
    source=OUT/'arm01'
    report={}
    for mode in ('debug','release'):
        ids=[]
        part=fields('dream',OUT=source,edition=1330)
        # Cover all ID values in the existing ordinary and wide receiver range,
        # including unused gaps. This injects records, not ROM header approvals.
        for board in range(0x7c,0xba):
            name='ex5w' if board in (0xb7,0x90,0x9c,0xa3) else 'common'
            def plan(p):
                return execute(arm,mode,'probe',p,CARTS={name:(board,)},GAMES={'probe':(name,0)})
            result=plan(part)
            assert result['valid'] and result['plans'],(board,result)
            ids.append(board)
        def test(p,valid):
            result=execute(arm,mode,'dream',p,CARTS=CARTS,GAMES=GAMES)
            assert bool(result['valid'])==valid and result['error']==(0 if valid else 3),result
            return result
        mixed=fields('dream',OUT=CORE,edition=1329)
        mixed[4][0]=0
        test(mixed,True)
        mixed[4][0]=0x10<<36
        test(mixed,True)
        mixed[4][1]|=4<<36
        test(mixed,False)
        mixed[4][1]&=~(4<<36)
        mixed[4][0]=0xff<<36
        test(mixed,False)
        part[4][0]=0x10<<36
        assert test(part,True)['mask']==0x1a
        def receiver_reject(code):
            try:
                test(part,False)
            except AssertionError as exc:
                key,block,phase,reason=exc.args[0]
                assert key=='dream' and phase==5 and bytes(reason)==bytes([code])
            else:
                raise AssertionError('malformed input reached planner')
        part[4][0]=1<<44
        receiver_reject(12)
        part[4][0]=0
        part[1][0]=8
        receiver_reject(10)
        report[mode]=dict(id_values=ids,accept=['blank','mixed','mixed OBJ clipped','only OBJ clipped'],
                          reject=['incompatible OBJ clip','invalid mask','palette epoch','row index'])
        print('PASS universal',mode,len(ids),flush=True)
    (arm/'generic.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    for test_name in sys.argv[2:] or ['generic','cold']:
        {'generic':generic,'cold':cold}[test_name](OUT/sys.argv[1])
