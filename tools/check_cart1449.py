# SPDX-License-Identifier: MIT
"""Validate inserted and retained routes using the linked 1449 ARM."""
from prepare_cart1449 import ARM,BASE,PRIOR,GAMES,OUT,MODES,rom
import check_cart1424 as check
from unittest.mock import patch
from check_cart_state1059 import state
from check_surom1085 import Machine,fat16,classify
from zlib import crc32
from zipfile import ZipFile
import json,sys,traceback

def routes(mode):
    with ZipFile(PRIOR/'handoff'/f'NES-1448-{mode.upper()}-SD-ROOT.zip') as z:
        installed=set(json.loads(z.read('manifest.json'))['files'])
    report=check.routes(ARM,mode,installed,baseline=BASE,replacements={})
    old=Machine(BASE/mode/'link/src',fat16())
    now=Machine(ARM/mode/'link/src',fat16())
    count=0
    for game,(chip,name,words) in GAMES.items():
        raw=rom(game).read_bytes()
        h=raw[:16]
        assert classify(old,h,len(raw))==chip and classify(now,h,len(raw))==chip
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
    slot=read_slot(key,side)[1] if side else (folder(key)/(key+'-gameplay.bin')).read_bytes()
    bat=bool(raw[6]&2)
    for mode in MODES:
        assert state(chip,crc32(raw),len(raw)-16,8*words,root=ARM,mode=mode,
                     has_battery=bat,header_battery=bat,check_lengths=True,gameplay=slot)==slot
        print('PASS',mode,key,len(slot))
    (ARM/(key+side+'-save.json')).write_text(json.dumps(dict(bytes=len(slot),battery=bat,modes=MODES)))

if __name__=='__main__':
    bad=[]
    check.BASE=BASE
    for test in sys.argv[1:] or [*GAMES,'routes','retained','save-gim-a','save-gim-b','save-lag-a','save-jbr-a']:
        try:
            if test=='routes':
                for mode in MODES:routes(mode)
            elif test=='retained':check.retained(ARM)
            elif test.startswith('save-'):slots(test[5:])
            else:
                with patch.multiple(check.linked,GAMES=GAMES,rom=rom):
                    check.linked.check(ARM,test,trace=True)
        except Exception:
            traceback.print_exc()
            bad.append(test)
    if bad:raise SystemExit(str(bad))
