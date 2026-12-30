# SPDX-License-Identifier: MIT
"""Resume the supplied local state at its wait loop, then follow A into battle."""
from pathlib import Path
import re
from unittest.mock import patch
from zlib import crc32
import probe_surom1085 as ref
from prepare_fps1442 import OUT as root
import test_cart1413 as rtl

dl=Path.home()/'Downloads'
ff=next(f for f in (dl/'nes8').glob('*.nes') if crc32(f.read_bytes())==0xcb387002)
def capture():
 ref.ROOT=root
 scripts=root/'tests/nes-functional'
 scripts.mkdir(exist_ok=True,parents=True)
 save=next(dl.glob('7e762cf6*1b*.nsv')).read_bytes()
 assert crc32(save[36:])==int.from_bytes(save[28:32],'little') and save[44:47]==bytes.fromhex('47ff4c')
 assert ff.read_bytes()[16+0xfff45:16+0xfff48]==bytes.fromhex('4c45ff')
 init=Path('tools/survey_slot_cart1426.lua').read_text()
 init=init.replace('11024','12040').replace('8976','9992').replace('13072','14088').replace('8192','32768').replace('{m.nesInternalRam','{m.nesChrRam,1800,8192},{m.nesInternalRam')
 init=init[:init.index(' local regs=')]+""" put(0x5100,bits(33,0,3));put(0x5101,3);put(0x5102,bits(33,2,3));put(0x5103,bits(33,4,3))
 put(0x5104,2)
 for i=0,1023 do put(0x5c00+i,data:byte(777+i)) end
 put(0x5104,bits(33,6,3));put(0x5105,bits(33,8,255));put(0x5113,bits(33,48,3))
 for i=0,3 do put(0x5114+i,bits(33,16+i*8,255)) end
 for i=0,7 do put(0x5120+i,i) end
 put(0x5203,bits(33,50,255));put(0x5204,bits(33,58,1)*128)
"""+init[init.index(' put(0x4017'):]
 init=re.sub(r" s\['mapper.*\n",'',init).replace('assert(elapsed<=24)','assert(elapsed<=1200)').replace('preroll==30','preroll==25')
 src=Path('tests/nes-functional/play1102.lua').read_text()
 src=src[:src.index(' local dq=')]+""" emu.setInput({a=frame>5 and frame%20<5},0)
 """+src[src.index('end,emu.eventType.inputPolled)'):]
 init=init.replace('local function put(a,v) emu.write(a,v,m.nesMemory) end',"""
local history,exram={},{}
local function watch(a,v)
 if a>=0x5c00 then exram[a-0x5c00]=v end
 history[#history+1]=string.pack('<I2I2B',frame,a,v)
end
local function put(a,v)
 if a>=0x5100 and a<=0x5fff then watch(a,v) end
 emu.write(a,v,m.nesMemory)
end
emu.addMemoryCallback(function(a,v) if restored1442 then watch(a,v) end end,emu.callbackType.write,0x5100,0x5fff)
""").replace('restored=true','restored=true;restored1442=true')
 src=src.replace('local function dump',init+'\nlocal function dump').replace('frame=frame+1','if not restored then return end;frame=frame+1')
 src=src.replace('out:write(png,table.concat(shots))',"""for i=0,1023 do out:write(string.char(exram[i] or 0)) end
 out:write('HISTORY',table.concat(history),png)""")
 (scripts/'battle.lua').write_text(src)
 d=ref.run_script('battle',ff,'battle',root,disable_db=True,HEX=save[36:].hex(),FRAME=220,SU='false',HKROM='false',BLANK_NMI='false')
 state,h=d.split(b'HISTORY')
 events,png=h.split(b'\x89PNG',1)
 dst=root/'ref/ff220'
 dst.mkdir(exist_ok=True,parents=True)
 print(state[:80],len(state),len(events))
 (dst/'state').write_bytes(state)
 (dst/'events').write_bytes(events)
 (root/'battle.png').write_bytes(b'\x89PNG'+png)

def capture_pins(*args,adapt,**kwargs):
 def trace(tb):
  tb=adapt(tb)
  assert 'reg tracking=0;' in tb
  return tb.replace('reg tracking=0;', '''reg tracking=0;
 integer log1442=$fopen("updates.txt","w");
 always @(posedge clk)if(mem.chr_changed)
   $fdisplay(log1442,"%h %h",mem.ppu_address,mem.ppu_data);
 ''')
 rtl_run(*args,adapt=trace,pins_only=True,extra_output='updates.txt',**kwargs)

rtl_run=rtl.run
if __name__=='__main__':
 import sys
 if 'ref' in sys.argv:capture()
 else:
  with patch.object(rtl,'OUT',root),patch.dict(rtl.TRIAL,{'ff':'m5f'}),patch.object(rtl,'rom',lambda _:ff):
   with patch.object(rtl,'run',capture_pins):
    rtl.replay('ff:220:battle')
