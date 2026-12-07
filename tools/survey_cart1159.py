"""Sample live MMC5 ports and actual CHR RAM writes before sizing new boards."""
from play_cart1159 import OUT,ref,Path,crc32,tempfile
from collections import defaultdict
import json,struct
LUA="""local out=assert(io.open(@OUT@,"wb"))
local f,mask=0,0
local m=emu.memType
local function log(a,v)
 local s=emu.getState()
 out:write(string.pack('<I2I2BBi2',f,a,v,mask,s['ppu.scanline']))
end
emu.addMemoryCallback(log,emu.callbackType.write,0x5100,0x5206)
emu.addMemoryCallback(function(a,v)
 if a==0x2001 then mask=v end
 if a==0x2007 then
  local s=emu.getState()
  local addr=s['ppu.videoRamAddr']&0x3fff
  if addr<8192 then
   local p=emu.convertAddress(addr,m.nesPpuMemory)
   if p and p.address and p.address>=0 then
    out:write(string.pack('<I2I2BBi2',f,0x2007,p.address>>10,mask,s['ppu.scanline']))
   end
  end
 end
end,emu.callbackType.write,0x2000,0x2007)
emu.addEventCallback(function()
 emu.setInput({start=f>=90 and f<760 and f%123<6,a=f>180 and f%29<6,down=f>1360 and f%280<5},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 f=f+1
 if f==7212 then log(0,0);out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
def survey(tag,crc):
    path=next(f for f in (Path.home()/'Downloads/nes6').glob('*.nes') if crc32(f.read_bytes())==crc)
    raw=path.read_bytes()
    ref.ROOT=OUT/'ports'
    lua=ref.ROOT/'tests/nes-functional/mapper.lua'
    lua.parent.mkdir(parents=True,exist_ok=True)
    lua.write_text(LUA)
    with tempfile.TemporaryDirectory() as td:
        test=Path(td)/(tag+Path(td).name+'.nes')
        test.write_bytes(raw)
        data=ref.run_script(tag,test,'mapper',ref.ROOT,disable_db=True)
    return analyze(raw,crc,data)

def analyze(raw,crc,data):
    prior={}
    changes=set()
    first={}
    regs=defaultdict(set)
    active=set()
    events=list(struct.iter_unpack('<HHBBh',data))
    assert events[-1][0:2]==(7212,0)
    for f,a,v,mask,line in events[:-1]:
        regs[f'{a:04x}'].add(v)
        if a==0x2007:first.setdefault(v,f)
        if 0x5120<=a<=0x512b:
            if mask&24 and 0<=line<240:
                active.add(f)
                if a in prior and prior[a]!=v:changes.add(f)
            prior[a]=v
    assert regs['2007']
    return dict(crc32=f'{crc:08x}',header=raw[:16].hex(),frames=7212,active_bank_frames=len(active),
                active_changes=len(changes),last_first_write_frame=max(first.values()),
                registers_and_chr_kib_pages={k:sorted(v) for k,v in sorted(regs.items())})
if __name__=='__main__':
    for key,crc in [('z2',0xbc1f179e),('gaiden',0xf9970613)]:
        d=survey(key,crc)
        (OUT/(key+'.json')).write_text(json.dumps(d))
        print(key,len(d['registers_and_chr_kib_pages']['2007']),flush=True)
