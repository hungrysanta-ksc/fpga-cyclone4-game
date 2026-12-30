# SPDX-License-Identifier: MIT
"""Capture one active scrolling NMI reached from the actual slot at the same inputs."""
import struct,sys
from pathlib import Path
from unittest.mock import patch
from town1452 import OUT, ref, slot, story, inputs, rom
import jbr1451_test as core

def run(n=146):
    ref.ROOT=OUT
    d=OUT/'tests/nes-functional';d.mkdir(exist_ok=True,parents=True)
    base=Path('tests/nes-functional/play1102.lua').read_text()
    control="""local out=assert(io.open(@OUT@,"wb"))
"""+story()+"""
local frame=0
local ctrl,mask,sel,mir,ram,latch,irq,bank=168,248,0,0,0,0,0,0
local regs={0,0,0,0,0,0,0,0}
local shots={}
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
    control=control.replace('frame=frame+1','if not restored then return end; frame=frame+1').replace('@FRAME@',str(n)).replace('@BLANK_NMI@','false').replace('out:write(png,table.concat(shots))','''for i=0,1023 do out:write(string.char(exram[i])) end
 out:write("HISTORY")
 for a,v in pairs(history) do out:write(string.pack("<I2I2B",frame,a,v)) end
 out:write(png,table.concat(shots))''')
    (d/'move.lua').write_text(control)
    payload=slot()
    raw=ref.run_script('move'+str(n),rom('jbk'),'move',OUT,disable_db=True,HEX=payload.hex())
    state,rest=raw.rsplit(b'HISTORY',1)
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
    (cap/'jbk.png').write_bytes(b'\x89PNG'+shots.split(b'\x89PNG',1)[0])
    with patch.object(core,'OUT',OUT):
        live=core.snapshot(n)
    assert live[1800:263944]==payload[1800:263944]
    live[-24576:-8192]=payload[-24576:-8192]
    (cap/'checkpoint.bin').write_bytes(live)
    print(state.split(b'\n')[0],len(live))
if __name__=='__main__':run(int(sys.argv[1]))
