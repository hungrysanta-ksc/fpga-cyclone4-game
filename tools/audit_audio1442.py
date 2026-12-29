# SPDX-License-Identifier: MIT
"""Count register use only. No register stream/audio stored."""
import json
from pathlib import Path
from zlib import crc32
from prepare_fps1442 import OUT,ARM
from check_surom1085 import Machine,classify,fat16
import probe_surom1085 as ref

SCRIPT="""local out=io.open(@OUT@,'wb')
local frame,select=0,0
local groups={}
local function mark(k,v)
 local r=groups[k] or {0,frame,0}
 groups[k]=r
 r[1]=r[1]+1
 r[3]=math.max(r[3],v or 0)
end
emu.addMemoryCallback(function(a,v)
 if a>=0x8000 and @CHIP@==69 then
  if a<0xa000 then mark('select');return end
  if a<0xc000 then mark('bank');return end
  if a<0xe000 then select=v&15 else
   mark('psg'..select)
   if select>=8 and select<=10 and (v&16)~=0 then mark('envelope') end
   if select==7 and (v&56)~=56 then mark('noise') end
  end
 elseif @CHIP@==85 then
  if a==0x9010 then select=v&63 elseif a==0x9030 then
   if select<=7 then mark('patch') elseif select>=48 then mark('voice') elseif select>=32 then mark('key') else mark('freq') end
  elseif a>=0x8000 then mark(string.format('bank%04x',a)) end
 elseif @CHIP@==5 then
  if a>=0x5000 and a<0x5c00 then mark(string.format('reg%04x',a),a>=0x5100 and v or 0)
  elseif a>=0x5c00 and a<0x6000 then mark('exram') end
 elseif @CHIP@==19 then
  if a==0xf800 then select=v elseif a==0x4800 then
   mark('wave')
   if (select&127)==127 then mark('channels',1+((v>>4)&7)) end
   if select>=128 then select=128+((select+1)&127) end
  end
 end
end,emu.callbackType.write,0x4800,0xffff)
emu.addEventCallback(function()
 frame=frame+1
 if frame==3600 then
  for k,r in pairs(groups) do out:write(k..' '..table.concat(r,' ')..'\\n') end
  out:close();emu.stop(0)
 end
end,emu.eventType.endFrame)
"""
def audit(start=False):
    root=OUT/('audio-start' if start else 'audio')
    ref.ROOT=root
    d=root/'tests/nes-functional'
    d.mkdir(exist_ok=True,parents=True)
    controls='''emu.addEventCallback(function()
 emu.setInput({start=frame>180 and frame<1300 and frame%105<5,a=frame>350 and frame%31<5},0)
end,emu.eventType.inputPolled)
'''
    (d/'count.lua').write_text(SCRIPT.replace('local groups={}', 'local groups={}\n'+(controls if start else '')))
    m=Machine(ARM/'release/link/src',fat16())
    results={}
    for k,chip,folder,crc in [('5b',69,9,0x15f688b6),('vrc7',85,9,0xa1e48d00),('mmc5',5,9,0x4b69c694),('dds2',19,8,0xd8e481a4)]:
        path=next(f for f in (Path.home()/'Downloads'/f'nes{folder}').glob('*.nes') if crc32(f.read_bytes())==crc)
        b=path.read_bytes()
        trace=ref.run_script(k,path,'count',root,disable_db=True,CHIP=chip)
        counts={s[0]:list(map(int,s[1:])) for s in map(str.split,trace.decode().splitlines())}
        print(k,counts,flush=True)
        results[k]=dict(board=classify(m,b[:16],len(b)),events=counts)
    (root/'audit.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':
    import sys
    audit('start' in sys.argv)
