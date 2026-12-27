# SPDX-License-Identifier: MIT
"""Run both linked firmware images on disposable FAT volumes."""
from zipfile import ZipFile
from zlib import crc32
import json,sys,traceback
from unittest.mock import patch
import check_fps1408 as linked
from arm_cart1413 import OUT,BASE,OLD,GAMES
from play_cart1413 import D,rom
from check_boards1317 import routes
from check_cart_state1059 import state
from check_surom1085 import Machine,classify,fat16

def headers(arm,mode):
    m=Machine(arm/mode/'link/src',fat16())
    orig=Machine(BASE/mode/'link/src',fat16())
    n=0
    for game,(chip,name,words) in GAMES.items():
        data=rom(game).read_bytes()
        head=data[:16]
        assert not classify(orig,head,len(data)) and classify(m,head,len(data))==chip
        for size in (len(data)-1,len(data)+1):
            assert not classify(m,head,size)
            n+=1
        for i,bit in [(0,1),(6,4),(6,8)] + ([(8,16)] if head[7]&12==8 else []):
            h=bytearray(head)
            h[i]^=bit
            assert not classify(m,bytes(h),len(data)),(game,i,bit)
            n+=1
    with ZipFile(OLD/'handoff'/f'NES-1412-{mode.upper()}-SD-ROOT.zip') as z:
        installed=set(json.loads(z.read('manifest.json'))['files'])
    result=routes(arm,mode,installed,baseline=BASE,replacements={})
    result['negative_headers']=n
    (arm/f'{mode}-routes.json').write_text(json.dumps(result))
    print(mode,result,flush=True)

def recent(arm):
    # routes() covers the original 27 images. Include all four added in
    # 1408, the earlier Bandai control, and the next performance baseline.
    controls={k:(linked.rom(k),board,name) for k,(board,name,_) in linked.GAMES.items()}
    controls['contra']=(next(f for f in (D/'frame').glob('*.nes') if crc32(f.read_bytes())==0xc50a8304),0xa4,'axd')
    result={}
    for k,(path,board,name) in controls.items():
        raw=path.read_bytes()
        for root in (BASE,arm):
            for mode in ('debug','release'):
                linked.select(root,mode,raw,board,'/sd2snes/nes-'+name+'.bi3')
        result[k]=name
    (arm/'recent.json').write_text(json.dumps(result))
    print('PASS recent',result,flush=True)

def saves(arm,game,basename):
    chip,name,words=GAMES[game]
    raw=rom(game).read_bytes()
    bat=bool(raw[6]&2)
    slot=(OUT/(basename+'-gameplay.bin')).read_bytes()
    for mode in ('debug','release'):
        assert state(chip,crc32(raw),len(raw)-16,8*words,root=arm,
                     battery_bytes=32768 if game=='ff' else 8192,mode=mode,
                     has_battery=bat,header_battery=bat,check_lengths=True,gameplay=slot)==slot
        print('PASS',mode,game,len(slot),flush=True)

if __name__=='__main__':
    arm=OUT/sys.argv[1]
    failures=[]
    for case in sys.argv[2:] or ['routes','recent',*GAMES]:
        try:
            if case=='routes':
                for mode in ('debug','release'):headers(arm,mode)
            elif case=='recent':recent(arm)
            elif ':' in case:saves(arm,*case.split(':'))
            else:
                with patch.object(linked,'GAMES',GAMES),patch.object(linked,'rom',rom):
                    linked.check(arm,case,trace=True)
        except Exception:
            traceback.print_exc()
            failures.append(case)
    if failures:raise SystemExit(str(failures))
