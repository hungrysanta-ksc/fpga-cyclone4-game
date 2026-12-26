# SPDX-License-Identifier: MIT
"""Restore paired Jump II checkpoint payloads into the local Mesen reference."""
from play_fps1408 import REPO,rom,D,CARTS,ref,sys,json,struct,crc32
from board_fps1409 import OUT as BASE
OUT=BASE.parent/'nes-window1410'

def slot(key):
    game=key[:-1]
    raw=rom(game).read_bytes()
    name=f'{crc32(raw):08x}-{len(raw)-16:x}-1{key[-1]}-Famicom Ju.nsv'
    h=(D/name).read_bytes()
    state=h[36:]
    gen={'jka':3,'jkb':4,'jpa':1,'jumpa':1}[key]
    assert struct.unpack('<9I',h[:36])==(0x5353454e,1,CARTS[game],len(raw)-16,1,30472 if game=='jk' else 21264,gen,crc32(state),crc32(h[:32]))
    return state

def reference(key,end=170,button=8):
    root=OUT/key
    folder=root/'tests/nes-functional'
    folder.mkdir(parents=True,exist_ok=True)
    lua=(REPO/'tests/nes-functional/castle1114.lua').read_text()
    lua=lua[:lua.index(' for _,v in ipairs')] + """
 local ko=@KO@
 local off=ko and 1800 or 784
 local function copy(kind,at,n)
   assert(emu.getMemorySize(kind)>=n,'RAM '..tostring(kind)..' '..tostring(emu.getMemorySize(kind)))
   for i=0,n-1 do emu.write(i,src:byte(at+i+1),kind) end
 end
 copy(m.nesInternalRam,off+10240,2048)
 copy(m.nesNametableRam,off+8192,2048)
 copy(m.nesSpriteRam,520,256)
 copy(m.nesSaveRam,off+12288,8192)
 if ko then copy(m.nesWorkRam,off+20480,8192) end
 for i=0,31 do emu.write(i,src:byte(65+(i%4)*8+(i//4)),m.nesPaletteRam) end
 local function put(a,v) emu.write(a,v,m.nesMemory);reg(a,v) end
 if ko then
   put(0x5100,1);put(0x5101,0);put(0x5104,2)
   local nt=0
   for i=0,3 do nt=nt|(bits(33,i+28,1)<<(2*i)) end
   put(0x5105,nt);put(0x5102,bits(33,32,1)*2);put(0x5103,bits(33,33,1))
   put(0x5113,bits(33,44,1)*4)
   for i=0,3 do put(0x5114+i,128+bits(33,7*i,127)) end
   for i=0,1023 do emu.write(0x5c00+i,src:byte(777+i),m.nesMemory) end
   put(0x5203,bits(33,34,255));put(0x5204,bits(33,42,1)*128)
 else
   for i=0,7 do put(0x8000+i,bits(33,41+i,1)) end
   put(0x8008,bits(33,34,15));put(0x8009,bits(33,38,3));put(0x800b,bits(33,16,255))
   put(0x800c,bits(33,24,255));put(0x800a,bits(33,32,1));put(0x800d,bits(33,40,1)*32)
 end
 for i=0,8191 do emu.write(i,src:byte(off+i+1),m.nesPpuMemory) end
 assert(emu.read(6,m.nesPpuMemory)==src:byte(off+7),'CHR restore')
 """+lua[lua.index(' emu.write(0x2000'):]
    lua=lua.replace("bits(1,16,255)==0x48 and 1 or 2","bits(1,16,255)==0xcd and 3 or 2").replace("assert(emu.read(pc,m.nesMemory)==bits(1,16,255))","assert(emu.read(pc,m.nesMemory)==bits(1,16,255),'PC '..pc..' value '..emu.read(pc,m.nesMemory))")
    lua=lua[:lua.index('emu.addMemoryCallback')] + r"""
local snap=''
local events={}
local function event(a,v)
 if field<0 then return end
 if a==0 then ctrl=v elseif a==1 then mask=v end
 if a>=0x5100 then reg(a,v) end
 local s=emu.getState()
 events[#events+1]=string.pack('<i2I2I2B',s['ppu.scanline'],s['ppu.cycle'],a,v)
end
emu.addMemoryCallback(function(a,v)
 if (a&7)~=7 then event(a&7,v) end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(event,emu.callbackType.write,0x5100,0x5206)
emu.addMemoryCallback(event,emu.callbackType.write,0x8000,0x800d)
emu.addMemoryCallback(function(a)
 if pending then pending=false;local ok,err=pcall(init);if not ok then log:write(err);log:close();emu.stop(1);return end;field=0;return bits(1,16,255) end
end,emu.callbackType.exec,0x8000,0xffff)
local nmi=@KO@ and 0x5c02 or 0x502
emu.addMemoryCallback(function(a)
 if field<0 or (field~=6 and field~=106 and field~=130 and field~=144) then return end
 local s=emu.getState()
 if s['ppu.scanline']<240 then return end
 local meta=table.concat({field,a,s['cpu.sp'],s['cpu.ps'],s['cpu.a'],s['cpu.x'],s['cpu.y'],
  ctrl,mask,0,0,0,0,0,0,s['ppu.videoRamAddr'],s['ppu.tmpVideoRamAddr'],
  s['ppu.scanline'],s['ppu.cycle'],0,2,4,5,6,7,0,1},' ')..'\n'
 local ram=string.pack('<I4',8192)..dump(m.nesSaveRam,8192)
 local ex=string.rep('\0',1024)
 if @KO@ then
  ram=ram..string.pack('<I4',8192)..dump(m.nesWorkRam,8192)
  local buf={}
  for i=0,1023 do buf[i+1]=string.char(emu.read(0x5c00+i,m.nesMemory)) end
  ex=table.concat(buf)
 else ram=ram..string.pack('<I4',0) end
 local chr=dump(m.nesPpuMemory,8192)
 local data=meta..dump(m.nesInternalRam,2048)..dump(m.nesNametableRam,2048)..dump(m.nesSpriteRam,256)..dump(m.nesPaletteRam,32)..ram..string.pack('<I4',8192)..chr..ex
 if not @KO@ then data=data..chr..string.pack('<I4',8193) end
 snap=string.pack('<I4',#data)..data..table.concat(history)
end,emu.callbackType.exec,nmi,nmi)
emu.addEventCallback(function() emu.setInput({a=field>=@FIRST@ and field<@FIRST@+5},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if field<0 then pending=true;return end
 local png=emu.takeScreenshot()
 local data=table.concat(events)
 log:write(string.pack('<I4I4I4I4',field,#data,#png,#snap),data,png,snap)
 snap=''
 events={}
 field=field+1
 if field==@END@ then log:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    if key=='jpa':
        # Mesen's mapper 153 can expose no writable CHR through the memory API.
        # Seed the pattern port with the real slot and track subsequent PPU writes.
        lua=lua.replace("a=field>=@FIRST@ and field<@FIRST@+5", """a=(field>=8 and field<13) or (field>=68 and field<73) or (field>=135 and field<140) or (field>=175 and field<180),
 right=field>=92 and field<97,down=(field>=48 and field<53) or (field>=112 and field<117)""")
        lua=lua.replace('field~=144','field~=144 and field~=260 and field~=300')
        lua=lua.replace('local history={}',"""local chr={}
for i=0,8191 do chr[i]=src:byte(785+i) end
local nw=0
emu.addMemoryCallback(function(a,v) chr[a]=v;nw=nw+1 end,emu.callbackType.write,0,8191,emu.cpuType.nes,m.nesPpuMemory)
emu.addMemoryCallback(function(a) return chr[a] end,emu.callbackType.read,0,8191,emu.cpuType.nes,m.nesPpuMemory)
local function patterns()
 local bytes={}
 for i=0,8191 do bytes[i+1]=string.char(chr[i]) end
 return table.concat(bytes)
end
local history={}""").replace("emu.read(6,m.nesPpuMemory)==src:byte(off+7)","chr[6]==src:byte(off+7)").replace("local chr=dump(m.nesPpuMemory,8192)","local chr=patterns()").replace("8193)","nw)")
    (folder/'replay.lua').write_text(lua.replace('log:write(err);log:close();emu.stop(1)','log:write(err);log:close();emu.stop(0)'))
    ref.ROOT=root
    data=ref.run_script(key,rom(key[:2]),'replay',root,disable_db=True,SLOT=json.dumps(slot(key).hex()),KO=str(key[:2]=='jk').lower(),FIRST=button,END=end)
    pos=0;ev=[]
    for i in range(end):
        j,n,k,count=struct.unpack_from('<IIII',data,pos);pos+=16
        if not i and j:raise ValueError(data[:200])
        assert i==j
        ev.append(list(struct.iter_unpack('<hHHB',data[pos:pos+n])));pos+=n
        (root/f'{i}.png').write_bytes(data[pos:pos+k]);pos+=k
        if count:
            length=struct.unpack_from('<I',data,pos)[0]
            cap=root/'ref'/(key[:2]+str(i))
            cap.mkdir(parents=True,exist_ok=True)
            (cap/'state').write_bytes(data[pos+4:pos+4+length])
            (cap/'events').write_bytes(data[pos+4+length:pos+count])
            pos+=count
    assert pos==len(data)
    (root/'events.json').write_text(json.dumps(ev))
    print(key,len(data),max(map(len,ev)),flush=True)

def following_adv():
    # Match the inputs that produced the existing 1408 NMI 1860 seed.
    from play_cart1102 import capture
    ref.ROOT=OUT
    p=REPO/'tests/nes-functional/play1102.lua'
    script=OUT/p.relative_to(REPO)
    script.parent.mkdir(exist_ok=True,parents=True)
    script.write_text(p.read_text().replace(' local dq=@SU@',
        ' if true then emu.setInput({a=frame>240 and frame%23<4,start=frame>145 and frame<940 and frame%109<5},0);return end\n local dq=@SU@'))
    dest=OUT/'adv-next'
    dest.mkdir(exist_ok=True)
    capture('adv',1861,OUT=dest,rom=rom,disable_db=True)

if __name__=='__main__':
    for k in sys.argv[1:]:
        if k=='adv':following_adv()
        else:reference(k,310 if k=='jpa' else 170)
