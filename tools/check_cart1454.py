# SPDX-License-Identifier: MIT
"""Validate inserted and retained routes using the linked 1454 ARM."""
from prepare_cart1454 import ARM,BASE,PRIOR,GAMES,OUT,MODES,rom
import check_cart1424 as check
from unittest.mock import patch
from check_cart_state1059 import state
from check_surom1085 import Machine,fat16,classify
from zlib import crc32
from zipfile import ZipFile
from pathlib import Path
import json,sys,traceback

def routes(mode):
    with ZipFile(PRIOR/'handoff'/f'NES-1453-{mode.upper()}-SD-ROOT.zip') as z:
        installed=set(json.loads(z.read('manifest.json'))['files'])
    report=check.routes(ARM,mode,installed,baseline=BASE,replacements={})
    old=Machine(BASE/mode/'link/src',fat16())
    now=Machine(ARM/mode/'link/src',fat16())
    count=0
    for game,(chip,name,words) in GAMES.items():
        raw=rom(game).read_bytes()
        h=raw[:16]
        assert classify(now,h,len(raw))==chip
        assert classify(old,h,len(raw))==chip
        for i,mask in [(0,1),(6,2),(6,4),(6,8),(7,1),(8,16),(10,1),(11,1)]:
            d=bytearray(h)
            d[i]^=mask
            assert classify(now,bytes(d),len(raw))!=chip
            count+=1
    report['malformed_or_other_wiring']=count
    (ARM/f'{mode}-routes.json').write_text(json.dumps(report))
    print(mode,report)

def slots(key):
    from test_cart1445 import folder
    from test_cart1446 import slot as read_slot
    key,_,side=key.partition('-')
    chip,name,words=GAMES[key]
    raw=rom(key).read_bytes()
    if key=='jbk':
        import struct
        data=(Path.home()/'Downloads/5106b981-100000-1a-Just Breed.nsv').read_bytes()
        slot=data[36:]
        seq=struct.unpack_from('<I',data,24)[0]
        assert struct.unpack('<4s8I',data[:36])==(b'NESS',1,crc32(raw),len(raw)-16,1,len(slot),seq,crc32(slot),crc32(data[:32]))
        assert len(slot)==8*words
    elif key=='lag' and side=='a':
        from hashlib import sha256
        from metrics_lag1451 import SEED_SHA
        slot=(OUT.parent/'nes-window1447/captures/laga/lag-gameplay.bin').read_bytes()
        assert sha256(slot).hexdigest()==SEED_SHA
    else:
        slot=read_slot(key,side)[1] if side else (folder(key)/(key+'-gameplay.bin')).read_bytes()
    bat=bool(raw[6]&2)
    for mode in MODES:
        assert state(chip,crc32(raw),len(raw)-16,8*words,root=ARM,mode=mode,
                     battery_bytes=32768 if key=="jbk" else 8192,has_battery=bat,header_battery=bat,check_lengths=True,gameplay=slot)==slot
        print('PASS',mode,key,len(slot))
    from hashlib import sha256
    (ARM/(key+side+'-save.json')).write_text(json.dumps(dict(bytes=len(slot),battery=bat,modes=MODES,
            payload_sha256=sha256(slot).hexdigest())))

def tenchi():
    from test_fps1438 import SAVE,rom as palace
    from battle1450 import ROM
    import struct
    dl=SAVE.parent
    for label,game,path,board,size in [('cool',palace('ten'),SAVE,0xbf,78608),
                       ('m5u',ROM,dl/'f0bb7202-100000-1b-Tenchi o K (2).nsv',0x84,22280)]:
        raw=game.read_bytes()
        f=path.read_bytes()
        data=f[36:]
        seq=struct.unpack_from('<I',f,24)[0]
        assert struct.unpack('<4s8I',f[:36])==(b'NESS',1,crc32(raw),len(raw)-16,1,size,seq,crc32(data),crc32(f[:32]))
        assert len(data)==size
        for mode in MODES:
            cpu=Machine(ARM/mode/'link/src',fat16())
            assert classify(cpu,raw[:16],len(raw))==board
            assert state(board,crc32(raw),len(raw)-16,size,root=ARM,mode=mode,has_battery=True,
                         header_battery=True,check_lengths=True,gameplay=data)==data
            print('PASS',mode,label,seq,len(data),flush=True)
        (ARM/(label+'-save.json')).write_text(json.dumps(dict(id=hex(board),crc=hex(crc32(raw)),
             serial=seq,bytes=len(data),modes=MODES)))

if __name__=='__main__':
    bad=[]
    check.BASE=BASE
    for test in sys.argv[1:] or [*GAMES,'routes','retained','save-gim-a','save-gim-b','save-lag-a','save-lag-b','save-jbr-a','save-jbk','tenchi']:
        try:
            if test=='routes':
                for mode in MODES:routes(mode)
            elif test=='tenchi':tenchi()
            elif test=='retained':check.retained(ARM)
            elif test.startswith('save-'):slots(test[5:])
            else:
                with patch.multiple(check.linked,GAMES=GAMES,rom=rom):
                    check.linked.check(ARM,test,trace=True)
        except Exception:
            traceback.print_exc()
            bad.append(test)
    if bad:raise SystemExit(str(bad))
