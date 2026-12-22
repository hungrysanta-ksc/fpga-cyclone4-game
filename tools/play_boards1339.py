# SPDX-License-Identifier: MIT
"""Capture SH2 gameplay NMIs, ordered mapper writes and post-latch PPU samples."""
from pathlib import Path
import sys,json
from zlib import crc32
from prepare_boards1339 import OUT,REPO
import probe_surom1085 as ref

CAP=OUT/'captures'
CARTS={'m165':(0x8e,19,17,0),'m165x':(0x8e,19,18,0)}
GAMES={'v43':('m165',0x885f3408),'fire010':('m165x',0x7aabbb0c),'fire14':('m165x',0x680b27f3)}
SCENES={key:key for key in GAMES}
FRAMES={key:2220 for key in GAMES}


def rom(game):
    return next(f for f in (Path.home()/'Downloads/test').glob('Fire Emblem*.nes') if crc32(f.read_bytes())==GAMES[game][1])


def capture(game):
    CAP.mkdir(exist_ok=True)
    frame=FRAMES[game]
    folder=CAP/game
    lua=(REPO/'tests/nes-functional/play1102.lua').read_text()
    lua=lua.replace(' bank=v','').replace('local m=emu.memType',"""local m=emu.memType
for _,base in ipairs({0xfd0,0xfe8,0x1fd0,0x1fe8}) do
 for _,kind in ipairs({emu.callbackType.read,emu.callbackType.write}) do
  emu.addMemoryCallback(function(a)
   local b=1<<(a>>12)
   bank=(bank&(~b))|(((a&0xff8)==0xfe8) and b or 0)
  end,kind,base,base+7,emu.cpuType.nes,m.nesPpuMemory)
 end
end""")
    lua=lua[:lua.index(' local dq=')]+""" emu.setInput({
   start=frame>=60 and frame<1700 and frame%100<45,
   a=frame>=65 and frame%70>=45,b=frame>=550 and frame<=650,
   right=frame>=1900 and frame%400<40},0)
"""+lua[lua.index('end,emu.eventType.inputPolled)'):]
    lua=lua.replace('local function snap(a)','local first=nil\nlocal function snap(a)')
    lua=lua.replace(' out:write(table.concat({frame,a,',""" if first and frame<=first then return end
 out:write(table.concat({frame,a,""")
    lua=lua.replace('out:write(png,table.concat(shots));out:close();emu.stop(0)',"""
 out:write(png)
 if not first then
  first=frame
  out:write("FRAME1339NEXT")
 else
  out:close();emu.stop(0)
 end""")
    fn=folder/'tests/nes-functional/play1102.lua'
    fn.parent.mkdir(parents=True,exist_ok=True)
    fn.write_text(lua)
    ref.ROOT=folder
    data=ref.run_script(game,rom(game),'play1102',folder,disable_db=True,FRAME=frame,SU='false',HKROM='false',BLANK_NMI='false')
    a,b=data.split(b'FRAME1339NEXT')
    for i,(base,raw) in enumerate(((CAP,a),(CAP/'following',b))):
        base.mkdir(exist_ok=True)
        print(game,raw.split(b'\n')[0][:130],flush=True)
        (base/(game+'.trace')).write_bytes(raw)
        (base/(game+'.png')).write_bytes(raw[raw.index(b'\x89PNG'):])
        assert int(raw.split(b' ',1)[0])==frame+i


def stream(game):
    """Record every mapper write/PPU trigger and both frame-end CHR windows."""
    folder=OUT/'streams'/game
    fn=folder/'tests/nes-functional/stream1339.lua'
    fn.parent.mkdir(parents=True,exist_ok=True)
    fn.write_text("""local out=assert(io.open(@OUT@,"wb"))
local frame=0
local mem=emu.memType
local mask,ctrl=0,0
emu.addMemoryCallback(function(a,v)
 if a%8==1 then mask=v elseif a%8==0 then ctrl=v end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addEventCallback(function()
 emu.setInput({start=frame>=60 and frame<1700 and frame%100<45,
   a=frame>=65 and frame%70>=45,b=frame>=550 and frame<=650,
   right=frame>=1900 and frame%400<40},0)
end,emu.eventType.inputPolled)
local function record(kind,a,v)
 out:write(string.format("%d %04x %06x\\n",kind,a,v))
end
emu.addMemoryCallback(function(a,v) record(0,a,v) end,emu.callbackType.write,0x8000,0xffff)
for _,base in ipairs({0xfd0,0xfe8,0x1fd0,0x1fe8}) do
 for _,kind in ipairs({emu.callbackType.read,emu.callbackType.write}) do
  emu.addMemoryCallback(function(a) record(1,a,0) end,kind,base,base+7,emu.cpuType.nes,mem.nesPpuMemory)
  -- With rendering disabled, a CPU $2007 transfer also presents the
  -- incremented address. The last write can stop just before a latch.
  for _,step in ipairs({1,32}) do
   emu.addMemoryCallback(function(a)
    if (mask&24)==0 and (((ctrl&4)==4) and 32 or 1)==step then record(5,a+step,a) end
   end,kind,base-step,base-step+(step==1 and 0 or 7),emu.cpuType.nes,mem.nesPpuMemory)
  end
 end
end
emu.addEventCallback(function()
 frame=frame+1
 record(2,0,mask)
 record(3,frame,0)
 for a=0,4096,4096 do
  local p=assert(emu.convertAddress(a,mem.nesPpuMemory,emu.cpuType.nes))
  assert(p.memType==mem.nesChrRom or p.memType==mem.nesChrRam)
  record(4,a,(p.memType==mem.nesChrRam and 0x23b000 or 0x200000)+p.address)
 end
 if frame==7212 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
""")
    ref.ROOT=folder
    data=ref.run_script(game,rom(game),'stream1339',folder,disable_db=True)
    compact(game)


def compact(game):
    # Only the last FD/FE access to each pattern table determines its
    # latch at the next sample. Never discard a CPU write or a sample.
    folder=OUT/'streams'/game
    counts=[0]*6
    ram=high=kept=0
    last={}
    increments={}
    frame=0
    with (folder/(game+'.trace')).open('rb') as trace,(folder/'replay.txt').open('wb') as replay:
        for line in trace:
            k=line[0]-48
            counts[k]+=1
            if k==2:
                if frame+1 in increments:increments[frame+1]['mask']=int(line.split()[2],16)
                continue
            if k==5:
                increments.setdefault(frame+1,dict(visible_bus=[]))['visible_bus'].append(line[2:6].decode())
                line=b'1'+line[1:]
            if k in (1,5):
                last[line[2]]=line
                continue
            if k==3:
                frame+=1
                if any(int(r.split()[2],16) for r in last.values()):
                    increments[frame]['only_increment']=True
                replay.writelines(last.values())
                kept+=len(last)
                last.clear()
            if k==4:
                v=int(line.split()[2],16)
                ram+=v==0x23b000
                high+=0x220000<=v<0x23b000
            replay.write(line)
    assert counts[3]==7212 and counts[4]==14424 and counts[0] and counts[1] and ram
    info=dict(frames=counts[3],writes=counts[0],triggers=counts[1],retained=kept,windows=counts[4],ram=ram,upper_rom=high)
    info['post_increment']=counts[5]
    info['retained_increment_frames']=[f for f,u in increments.items() if u.get('only_increment')]
    (folder/'report.json').write_text(json.dumps(info))
    (folder/'usage.json').write_text(json.dumps(increments))
    print(game,info,flush=True)


if __name__=='__main__':
    for game in sys.argv[1:] or [*GAMES,'streams']:
        if game.startswith('stream-'):stream(game[7:])
        elif game=='streams':
            for key in GAMES:stream(key)
        elif game=='compact':
            for key in GAMES:compact(key)
        else:capture(game)
