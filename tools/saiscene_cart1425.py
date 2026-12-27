# SPDX-License-Identifier: MIT
"Compare the real JH core's slot counts to Mesen during the first blink."
from unittest.mock import patch
from pathlib import Path
import sys
from saitest_cart1425 import INPUT, OUT, TRIAL, ref, rom


def capture(fields_to_record=(805,806,807,808)):
    from play_cart1102 import capture
    src=Path('tests/nes-functional/play1102.lua')
    code=src.read_text().replace('local m=emu.memType', '''local m=emu.memType
local history={}
emu.addMemoryCallback(function(a,v)
 history[#history+1]=string.pack("<I2I2B",frame,a,v)
end,emu.callbackType.write,0x8000,0xffff)''')
    code=code[:code.index(' local dq=')]+' emu.setInput({'+INPUT.replace('f>=','frame>=').replace('f<','frame<').replace('f%','frame%')+'},0)\n'+code[code.index('end,emu.eventType.inputPolled)'):]
    code=code.replace('out:write(png,table.concat(shots))','out:write("HISTORY",table.concat(history),png,table.concat(shots))')
    (OUT/src).parent.mkdir(parents=True,exist_ok=True)
    (OUT/src).write_text(code)
    fields=(OUT/'r/frames').read_bytes()
    with patch.object(ref,'ROOT',OUT):
        for f in fields_to_record:
            folder=OUT/f'field{f}'
            folder.mkdir(exist_ok=True)
            capture('sai',f,OUT=folder,rom=rom,disable_db=True)
            raw=(folder/'sai.trace').read_bytes()
            state,record=raw.rsplit(b'HISTORY',1)
            record=record.split(b'\x89PNG',1)[0]
            meta,b=state.split(b'\n',1)
            assert int(meta.split()[0])==f
            pos=(f-420)*2348+12
            assert b[4096:4352]==fields[pos:pos+256]
            (folder/'events').write_bytes(record)
            (folder/'state').write_bytes(state+b'\x89PNG')


def check(trial=TRIAL):
    from test_cart1102 import run
    from jhtest_cart1424 import setup
    root=OUT/trial
    for f in (805,806,807):
        key='sai'+str(f)
        cap=OUT/f'field{f}'
        (root/(key+'.trace')).write_bytes((cap/'state').read_bytes())
        key,state,adapt=setup('sai',key,root,cap)
        run(key,OUT=root,GAMES={key:('jh',0)},CARTS={'jh':(0xc2,17,17,1)},
            seed=lambda _:state,rom=lambda _:rom('sai'),adapt=adapt,record_trace=True,
            pins_only=True,buttons=128)
    return counts(trial)


def counts(trial=TRIAL):
    import json
    expected={f:n for f,n,a in json.loads((OUT/'r/oam.json').read_bytes())['frames']}
    root=OUT/trial
    actual={}
    for f in (805,806,807):
        key='sai'+str(f)
        total=0
        for line in (root/(key+'-pins.txt')).read_bytes().splitlines():
            bits=int(line.split()[1].replace(b'x',b'0').replace(b'z',b'0'),16)
            y=(bits>>317)&511
            if y<231 and y%16==7 and (bits>>294)&5==5:
                total+=1
        print(f+1,total,expected[f+1],flush=True)
        actual[f+1]=total
    assert actual=={f:expected[f] for f in (806,807,808)},actual
    print('PASS 806..808 live PPU slots',actual,flush=True)
    return actual


if __name__=='__main__':
    for item in sys.argv[1:]:
        {'capture':capture,'check':check}[item]()
