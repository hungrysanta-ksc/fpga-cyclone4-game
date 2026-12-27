# SPDX-License-Identifier: MIT
"""Private no-input Mesen fetches for CS1 vertical scrolling. NMI k+1 shows k.

Run with "collect" once after the earlier star_cart1424.py OAM survey.
Every run compares all sampled pixels against independent Mesen screenshots.
"""
from functools import lru_cache
from unittest.mock import patch
from zlib import crc32
import struct, sys

from PIL import Image
import scene_fps1427 as scene
import probe_surom1085 as ref
from plan_cart1106 import fields
from late_fps1420 import mesen_palette

OUT=scene.OUT/'series'
WINDOWS=((1580,1620),(2419,2459))
LUA="""local out=assert(io.open(@OUT@,"wb"))
local frames,reads,watch,ntwatch,ctrl,mask=0,0,nil,nil,0,0
local page,rows,ntl,attr,lo={},{},0,0,0
local mt=emu.memType
local ct,m=emu.cpuType.nes,mt.nesPpuMemory
emu.addMemoryCallback(function() page={} end,emu.callbackType.write,0x8000,0xffff)
emu.addMemoryCallback(function(a,v)
 if a&7==0 then ctrl=v elseif a&7==1 then mask=v end
end,emu.callbackType.write,0x2000,0x3fff)
local function nt(a,v)
 if a&0x3c0==0x3c0 then attr=(v>>((ntl&2)|((ntl>>4)&4)))&3
 else ntl=a end
end
local function read(a,v)
 local i=reads
 reads=i+1
 local s=(i%84)//2
 local y=(i//84)-(s<32 and 1 or 0)
 if y<8 or y>=232 or s==31 then return end
 local p=page[a>>10]
 if p==nil then
  p=assert(emu.convertAddress(a,m,ct)).address&-1024
  page[a>>10]=p
 end
 local pa=p+(a&1023)
 if i%2==0 then
  lo=pa
  if s==0 then
   local r=emu.getState()
   rows[#rows+1]=string.pack('<I2I2BBB',r['ppu.videoRamAddr'],r['ppu.tmpVideoRamAddr'],r['ppu.xScroll'],ctrl,mask)
  end
 else
  assert(lo+8==pa)
  rows[#rows+1]=string.pack('<I2B',lo,attr)
 end
end
local function put(kind,n)
 local a={}
 for i=0,n-1 do a[#a+1]=string.char(emu.read(i,kind)) end
 out:write(table.concat(a))
end
local deferred=false
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frames=frames+1
 if deferred then
  local pic=emu.takeScreenshot()
  out:write(string.pack('<I4',#pic),pic)
  deferred=false
 end
 if watch then
  emu.removeMemoryCallback(watch,emu.callbackType.read,0,0x1fff,ct,m)
  emu.removeMemoryCallback(ntwatch,emu.callbackType.read,0x2000,0x2fff,ct,m)
  watch=nil
  out:write(string.pack('<I2I2',frames,reads),table.concat(rows))
  put(mt.nesSpriteRam,256)
  put(mt.nesPaletteRam,32)
  reads,rows=0,{}
  deferred=true
 end
 if frames>@STOP@ then out:close();emu.stop(0)
 elseif @ACTIVE@ then
  watch=emu.addMemoryCallback(read,emu.callbackType.read,0,0x1fff,ct,m)
  ntwatch=emu.addMemoryCallback(nt,emu.callbackType.read,0x2000,0x2fff,ct,m)
 end
end,emu.eventType.endFrame)
"""


def collect():
    assert crc32(scene.ROM.read_bytes())==scene.CRC
    folder=OUT/'tests/nes-functional'
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'scan.lua').write_text(LUA)
    active=' or '.join(f'(frames>={a} and frames<{b})' for a,b in WINDOWS)
    with patch.object(ref,'ROOT',OUT):
        data=ref.run_script('scan',scene.ROM,'scan',OUT,disable_db=True,ACTIVE=active,STOP=WINDOWS[-1][1])
    i=0
    owners=(scene.WORK/'owners.bin').read_bytes()
    for a,b in WINDOWS:
        for k in range(a,b):
            n,reads=struct.unpack_from('<HH',data,i)
            assert n==k+1 and reads==20244,(k,n,reads)
            i+=4
            e=i+224*(7+3*41)+288
            assert data[e-288:e-32]==owners[k*260+4:(k+1)*260]
            size=struct.unpack_from('<I',data,e)[0]
            (OUT/f'{k}.bin').write_bytes(data[i:e])
            (OUT/f'{k}.png').write_bytes(data[e+4:e+4+size])
            i=e+size+4
    assert i==len(data)
    print('captured',len(data),flush=True)


@lru_cache(None)
def source(k):
    """Return fields, CHR ROM, independent Mesen RGB for display k."""
    assert any(a<=k<b for a,b in WINDOWS)
    data=(OUT/f'{k}.bin').read_bytes()
    assert len(data)==224*130+288
    pattern=scene.ROM.read_bytes()[16+32768:]
    colors=list(data[-32:])
    oam=list(struct.iter_unpack('4B',data[-288:-32]))
    maps,rows,objs,raster=[],[],[],[]
    prev=None
    owners={}
    for y in range(224):
        # The 8 OBJ and first 2 BG fetches of the row occurred on the
        # preceding scanline. The following 31 BG pairs finish the row.
        row=data[130*y:130*(y+1)]
        v,t,fx,ctrl,mask=struct.unpack_from('<HHBBB',row,30)
        assert ctrl&0x38==16 and mask==30
        raster.append(v|(t<<15)|(fx<<30)|(((ctrl>>3)&7)<<33)|(mask<<36))
        bg=list(struct.iter_unpack('<HB',row[24:30]+row[37:]))
        fy=v>>12&7
        assert len(bg)==33 and all(addr&7==fy for addr,attr in bg)
        tags=[(addr>>4)|(attr<<14) for addr,attr in bg]
        if not fy or prev!=tags or (rows[-1]&7)!=fy-1:
            maps.extend(tags)
        rows.append((len(maps)//33-1)*8+fy)
        prev=tags
        rank=0
        for i,(top,tile,attr,x) in enumerate(oam):
            if not top<y+8<=top+8:
                continue
            addr=struct.unpack_from('<H',row,rank*3)[0]
            fine=y+7-top
            if attr&128:
                fine=7-fine
            assert addr&4095==tile*16+fine and not attr&28,(k,y,i,rank,addr,tile,fine)
            val=(addr>>4)|(((top-7)&511)<<13)|(x<<22)|((attr|((i&7)<<2))<<30)|((i>>3)<<46)
            if i not in owners or objs[owners[i]]&~(255<<38)!=val:
                owners[i]=len(objs)
                objs.append(val)
            objs[owners[i]]|=1<<(fine+38)
            rank+=1
            if rank==8:
                break
    assert len(maps)<=1056 and len(objs)<=64
    image=Image.open(OUT/f'{k}.png').convert('RGB').crop((0,8,256,232)).tobytes()
    return [maps,rows,objs,[],raster,colors,[],[]],pattern,image


def pixels(k):
    """Use primary OAM order, eight selected sprites per line, and NES BG priority."""
    (maps,rows,objs,_,raster,palette,_,_),pattern,expected=source(k)
    colors=[mesen_palette()[v] for v in palette]
    order=sorted(objs,key=lambda q:((q>>46)<<3)+((q>>32)&7),reverse=True)
    screen=bytearray()
    for y,row in enumerate(rows):
        idx=(row>>3)*33
        fx=(raster[y]>>30)&7
        sprites=[0]*256
        for obj in order:
            attr=obj>>30&255
            x=obj>>22&255
            dy=(y-(obj>>13))&511
            if dy>=8:
                continue
            sy=dy^7 if attr&128 else dy
            if not (obj>>(38+sy))&1:
                continue
            p=(obj&8191)*16+sy
            for j in range(min(8,256-x)):
                bit=j if attr&64 else 7-j
                px=((pattern[p]>>bit)&1)+2*((pattern[p+8]>>bit)&1)
                if px:
                    sprites[x+j]=16+4*(attr&3)+px+(attr&32)
        for x,obj in enumerate(sprites):
            tile=maps[idx+((x+fx)>>3)]
            p=(tile&16383)*16+(row&7)
            bit=7-((x+fx)&7)
            bg=((pattern[p]>>bit)&1)+2*((pattern[p+8]>>bit)&1)
            color=bg+4*(tile>>14) if bg else 0
            if obj and (not bg or not obj&32):
                color=obj&31
            screen.extend(colors[color])
    assert screen==expected,(k,sum(a!=b for a,b in zip(screen,expected,strict=True)))
    return len(screen)//3


def check_rtl(k):
    """Compare the Mesen-derived inputs with every word from the FPGA collector."""
    key='star'+str(k)
    captured=fields(key,OUT=scene.NEW,edition=1427)
    for j,(a,b) in enumerate(zip(captured,source(k)[0],strict=True)):
        assert len(a)==len(b),(k,j,len(a),len(b))
        for i,(x,y) in enumerate(zip(a,b)):
            assert x==y,(k,j,i,hex(x),hex(y))
    return [len(a) for a in captured]


if __name__=='__main__':
    if 'collect' in sys.argv:
        collect()
    for a,b in WINDOWS:
        for k in range(a,b):
            assert pixels(k)==57344
        print('checked',a,b,flush=True)
