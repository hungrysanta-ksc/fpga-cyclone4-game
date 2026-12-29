# SPDX-License-Identifier: MIT
"""Collect several live NMI snapshots at mapper/Talk pressure points in one replay."""
import struct
from pathlib import Path
from unittest.mock import patch
from path1454 import OUT,inputs
from town1452 import ref,slot,story,rom
import jbr1451_test as core

CASES={'talk':(159,5,0),'glyph':(321,5,0),'walk':(638,5,64)}

def run(extra=False):
    ref.ROOT=OUT
    d=OUT/'tests/nes-functional';d.mkdir(exist_ok=True,parents=True)
    base=Path('tests/nes-functional/play1102.lua').read_text()
    targets=sorted({n for start,size,_ in CASES.values() for n in range(start,start+size+1)})
    if extra:targets=[918,919,920,921]
    control="""local out=assert(io.open(@OUT@,"wb"))
"""+story()+"""
local frame=0
local ctrl,mask,sel,mir,ram,latch,irq,bank=168,248,0,0,0,0,0,0
local regs={0,0,0,0,0,0,0,0}
local shots={}
local frames={@TARGETS@}
local history,exram={},{}
for i=0,1023 do exram[i]=data:byte(777+i) end
emu.addMemoryCallback(function(a,v)
 if not restored then return end
 if a>=0x5c00 then exram[a-0x5c00]=v
 elseif a<0x4000 then
   if a%8==0 then ctrl=v elseif a%8==1 then mask=v end
 else history[a]=v end
end,emu.callbackType.write,0x2000,0x5fff)
"""+inputs()+base[base.index('local function dump(kind,n)'):]
    control=control.replace('frame>@FRAME@+400','frame>@FINAL@+4').replace('frame=frame+1','if not restored then return end; frame=frame+1').replace('if frame<@FRAME@','if not frames[frame]').replace('@FRAME@',str(targets[0])).replace('@BLANK_NMI@','false')
    control=control.replace('out:write(png,table.concat(shots));out:close();emu.stop(0)','''for i=0,1023 do out:write(string.char(exram[i])) end
 out:write("HISTORY")
 for a,v in pairs(history) do out:write(string.pack("<I2I2B",frame,a,v)) end
 out:write(png,"|NMI1454|")
 frames[frame]=false
 if frame==@FINAL@ then out:close();emu.stop(0) end''')
    (d/'pressure.lua').write_text(control)
    payload=slot()
    raw=ref.run_script('capture-extra' if extra else 'capture',rom('jbk'),'pressure',OUT,disable_db=True,HEX=payload.hex(),
                       FINAL=targets[-1],TARGETS=','.join(f'[{n}]=true' for n in targets))
    rows=raw.split(b'|NMI1454|')
    assert len(rows)==len(targets)+1 and rows[-1]==b''
    for n,row in zip(targets,rows[:-1],strict=True):
        state,rest=row.rsplit(b'HISTORY',1)
        assert n==int(state.split(b' ',1)[0])
        events,shots=rest.split(b'\x89PNG',1)
        regs={0x5100:3,0x5101:3,0x5102:(payload[264]>>2)&3,0x5103:(payload[264]>>4)&3,
              0x5104:(payload[286]>>4)&3,0x5105:68,0x5113:(payload[271]>>3)&3,0x5203:payload[287],0x5204:(payload[288]&2)<<6,0x5015:payload[271]&3}
        regs.update(dict(enumerate(payload[266:270],0x5114)))
        regs.update(dict(enumerate(payload[272:280],0x5120)))
        events=b''.join(struct.pack('<HHB',0,a,v) for a,v in regs.items())+events
        cap=OUT/'ref'/f'jbk{n}'
        cap.mkdir(parents=True,exist_ok=True)
        (cap/'events').write_bytes(events)
        (cap/'state').write_bytes(state)
        (cap/'jbk.png').write_bytes(b'\x89PNG'+shots)
        with patch.object(core,'OUT',OUT):
            live=core.snapshot(n)
        if n<=323:assert live[1800:263944]==payload[1800:263944]
        live[-24576:-8192]=payload[-24576:-8192]
        (cap/'checkpoint.bin').write_bytes(live)
        print(n,len(live),sum(x!=y for x,y in zip(payload[1800:263944],live[1800:263944])))

if __name__=='__main__':
    run()
    run(True)
