# SPDX-License-Identifier: MIT
"""Validate routing, boot traffic and actual gameplay slots on scratch FAT volumes."""
from zipfile import ZipFile
from zlib import crc32
from unittest.mock import patch
import json,sys,traceback
import check_fps1408 as linked
from arm_cart1424 import OUT,BASE,GAMES
from play_cart1424 import rom
from check_boards1317 import routes
from check_cart_state1059 import state
from check_surom1085 import Machine,classify,fat16

def headers(arm,mode):
    m=Machine(arm/mode/'link/src',fat16())
    prior=Machine(BASE/mode/'link/src',fat16())
    n=0
    for game,(chip,name,words) in GAMES.items():
        raw=rom(game).read_bytes()
        h=raw[:16]
        assert classify(prior,h,len(raw))==(chip if game=='bubble' else 0),game
        assert classify(m,h,len(raw))==chip,game
        for off,bit in [(0,1),(6,4),(6,8),(7,1)] + ([(8,16),(10,16)] if h[7]&12==8 else [(8,1)] if name=="jh" else []):
            x=bytearray(h)
            x[off]^=bit
            assert not classify(m,bytes(x),len(raw)),(game,off)
            n+=1
        for size in [len(raw)-1,len(raw)+1]:
            assert not classify(m,h,size)
            n+=1
    with ZipFile(BASE.parent/'handoff'/f'NES-1423-{mode.upper()}-SD-ROOT.zip') as z:
        installed=set(json.loads(z.read('manifest.json'))['files'])
    result=routes(arm,mode,installed,baseline=BASE,replacements={})
    result['new_negative_headers']=n
    (arm/f'{mode}-routes.json').write_text(json.dumps(result))
    print(mode,result,flush=True)

def retained(arm):
    from play_cart1413 import D,rom as rom8
    from arm_cart1413 import GAMES as games8
    checks={k:(linked.rom(k),id_,board) for k,(id_,board,_) in linked.GAMES.items()}
    checks.update({k:(rom8(k),id_,board) for k,(id_,board,_) in games8.items()})
    for k,crc,chip,board in [('contra',0xc50a8304,0xa4,'axd'),('star',0x54690480,0x81,'cs1')]:
        checks[k]=(next(f for f in (D/'frame').glob('*.nes') if crc32(f.read_bytes())==crc),chip,board)
    result={}
    for key,(path,chip,board) in checks.items():
        raw=path.read_bytes()
        for root in (BASE,arm):
            for mode in ('debug','release'):
                linked.select(root,mode,raw,chip,'/sd2snes/nes-'+board+'.bi3')
        result[key]=board
        print('PASS retained',key,board,flush=True)
    (arm/'retained.json').write_text(json.dumps(result))

def saves(arm,game,basename):
    chip,name,words=GAMES[game]
    raw=rom(game).read_bytes()
    bat=bool(raw[6]&2)
    slot=(OUT/(basename+'-gameplay.bin')).read_bytes()
    for mode in ('debug','release'):
        assert state(chip,crc32(raw),len(raw)-16,8*words,root=arm,mode=mode,
                     battery_bytes=8192,has_battery=bat,header_battery=bat,
                     check_lengths=True,gameplay=slot)==slot
        print('PASS',mode,game,len(slot),flush=True)

if __name__=='__main__':
    arm=OUT/sys.argv[1]
    failures=[]
    for case in sys.argv[2:] or ['routes','retained',*GAMES]:
        try:
            if case=='routes':
                for mode in ('debug','release'):headers(arm,mode)
            elif case=='retained':retained(arm)
            elif ':' in case:saves(arm,*case.split(':'))
            else:
                with patch.object(linked,'GAMES',GAMES),patch.object(linked,'rom',rom):
                    linked.check(arm,case,trace=True)
        except Exception:
            traceback.print_exc()
            failures.append(case)
    if failures:raise SystemExit(str(failures))
