# SPDX-License-Identifier: MIT
"""Replay independently captured NROM, MMC3 and TxSROM examples on the same ARM."""
from picture_boards1365 import OUT as BOARD,TREE,mm,rom,GAMES,CARTS,CASES,ack,fields,inspect_plans,execute
from prepare_fps1373 import OUT,BASE
from wire_galaga1304 import check
from verify_fps1373 import layout,blocks
from edge_galaga1309 import scenes
from itertools import islice
import sys,json
def main(arm):
    report={}
    inputs=BOARD/'trial04'
    for key in CASES:
        game=mm.game(key)
        name,crc=GAMES[game]
        chip,p,*_=CARTS[name]
        pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,(inputs/(key+'-pins.txt')).read_bytes().splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        assert len(pixels)==57344
        src=fields(key,OUT=inputs,edition=1322)
        data=rom(game).read_bytes()[16+(1<<p):]
        case=report[key]={}
        for label,fw,mode in [('before',BASE,'debug'),('debug',arm,'debug'),('release',arm,'release')]:
            delta=[]
            pix=inspect_plans({key:pixels},data,explicit_alt=True,differences=delta)
            rec=execute(fw,mode,key,src,CARTS=CARTS,GAMES={key.split('-')[0]:GAMES[game]},inspect_frame=pix)
            assert rec['valid'] and rec['reconstructed_pixels']==57344
            if label=='before':old=delta
            else:assert delta==old,(key,delta[:3],old[:3])
            case[label]=dict(plan=rec,cpu=ack(fw,inputs/TREE,inputs,key,1322,arm/'cross'/key/label,mode,chip))
        assert case['debug']==case['release']
        print(key,len(old),flush=True)
        (arm/'cross.json').write_text(json.dumps(report,indent=2))
    seq=[blocks(item[1],generation=i) for i,item in enumerate(islice(scenes(),12),1)]
    report['scroll']={mode:check(arm,mode,layout(arm,mode),seq) for mode in ('debug','release')}
    assert report['scroll']['debug']==report['scroll']['release']
    (arm/'cross.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main(OUT/sys.argv[1])
