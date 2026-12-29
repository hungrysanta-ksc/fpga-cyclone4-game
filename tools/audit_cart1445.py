# SPDX-License-Identifier: MIT
"""Count feature use, without exporting the ROM or a music trace."""
from prepare_cart1445 import OUT,GAMES,rom
from play_cart1445 import ref
from concurrent.futures import ThreadPoolExecutor
import json

LUA="""local file=assert(io.open(@OUT@,"wb"))
local emphasis,voices={},{ }
local frame,mask,sel=0,0,0
local last,streak,longest=0,0,0
local k="@GAME@"
emu.addMemoryCallback(function(a,v) if a%8==1 then mask=v end end,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(function(a,v)
 local channel=nil
 if k=='jbr' then
  if (a==0x5000 or a==0x5004) and (v&15)~=0 then channel=(a>>2)&1 end
 elseif k=='gim' then
  if a>>13==6 then sel=v end
  if a>>13==7 and sel>=8 and sel<=10 and (v&31)~=0 then channel=sel-8 end
 elseif k=='lag' and a>>12==9 then
  if (a&0x30)==0x10 then sel=v&63 end
  if (a&0x30)==0x30 and sel>=32 and sel<=37 and (v&16)~=0 then channel=sel-32 end
 end
 if channel then voices[channel]=(voices[channel] or 0)+1 end
end,emu.callbackType.write,0x5000,0xffff)
emu.addEventCallback(function()
 emu.setInput({start=frame>145 and (k=='lag' or frame<940) and frame%109<5,
               a=frame>240 and frame%23<4},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if (mask&24)~=0 then
  local index=mask>>5
  emphasis[index]=(emphasis[index] or 0)+1
  if index~=0 then
   streak=frame==last+1 and streak+1 or 1
   last=frame
   longest=math.max(longest,streak)
  end
 end
 if frame==@SAMPLE@ then file:write(emu.takeScreenshot()) end
 if frame==@COUNT@ then
  for i=0,7 do file:write(string.pack("<I4",emphasis[i] or 0)) end
  for i=0,5 do file:write(string.pack("<I4",voices[i] or 0)) end
  file:write(string.pack("<I4",longest))
  file:close()
  emu.stop(0)
 end
end,emu.eventType.endFrame)
"""
def check(k):
    from struct import unpack
    frames=8100 if k=='lag' else 5400
    # The endFrame screenshot at N+1 is the frame already on screen at
    # NMI entry (identical PNG). The capture starts with the next picture.
    sample=7802 if k=='lag' else 3002
    data=ref.run_script('use-'+k,rom(k),'usage',OUT,
        disable_db=True,GAME=k,COUNT=frames,SAMPLE=sample)
    assert data.startswith(b'\x89PNG')
    values=unpack('<15I',data[-60:])
    (OUT/(k+'-next.png')).write_bytes(data[:-60])
    result=dict(frames=frames,sample=sample,rendering_end_frame_by_emphasis=values[:8],
                channels_observed=sum(bool(x) for x in values[8:14]),longest_emphasis=values[-1])
    print(k,result,flush=True)
    return k,result

if __name__=='__main__':
    ref.ROOT=OUT
    path=OUT/'tests/nes-functional/usage.lua'
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(LUA)
    with ThreadPoolExecutor(3) as pool:
        report=dict(pool.map(check,GAMES))
    (OUT/'usage.json').write_text(json.dumps(report,indent=2)+'\n')
