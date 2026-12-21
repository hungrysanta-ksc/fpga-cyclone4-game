# SPDX-License-Identifier: MIT
import json,sys
from unittest.mock import patch
from pathlib import Path
from zlib import crc32
import play_cart1102 as old
import prepare_cart1102 as carts
import streams_boards1331 as streams
from prepare_boards1347 import OUT,SMALL,LARGE

GAMES={k:old.GAMES[k] for k in ('kirby','adv','cap')}
GAMES['lickle']=('m4-32',0x6a79506a)
CARTS={k:carts.CARTS[k] for k in ('chrrom','m4-32')}
SCENES={k:k for k in GAMES}
ORIGINAL={k:LARGE if c=='chrrom' else SMALL for k,(c,_) in GAMES.items()}
CAP=OUT/'captures'
FRAMES=dict(kirby=1350,adv=1350,cap=11600,lickle=1950)


def rom(key):
    return next(f for f in (Path.home()/'Downloads/test').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])


def capture(key,frame,folder):
    # Select kickoff instead of repeatedly reading team information.
    original=Path.read_text
    def buttons(path,*args,**kwargs):
        text=original(path,*args,**kwargs)
        if key=='cap' and path.name=='play1102.lua':
            text=text.replace('a=frame>125 and (not dq','a=(frame<9440 or frame>=9600) and frame>125 and (not dq')
            text=text.replace('down=dq and','down=(frame>=9480 and frame<9570 and frame%30<5) or dq and')
        return text
    with patch.object(Path,'read_text',buttons):
        old.capture(key,frame,OUT=folder,rom=rom,disable_db=True)


if __name__=='__main__':
    for d in (CAP,CAP/'following',OUT/'streams'):d.mkdir(exist_ok=True)
    if 'capture' in sys.argv:
        for key,frame in FRAMES.items():
            capture(key,frame,CAP)
            actual=int((CAP/(key+'.trace')).read_bytes().split()[0])
            capture(key,actual+1,CAP/'following')
    if 'streams' in sys.argv:
        with patch.multiple(streams,OUT=OUT,GAMES=GAMES,CARTS=CARTS,rom=rom):
            records={key:streams.collect(key) for key in GAMES}
        (OUT/'streams/report.json').write_text(json.dumps(records,indent=2))
