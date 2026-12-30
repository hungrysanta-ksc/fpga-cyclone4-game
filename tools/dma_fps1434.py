# SPDX-License-Identifier: MIT
"""Compare row and strided VRAM DMA on the same linked Imur map deltas."""
import ctypes
import json
import os
from pathlib import Path
from struct import pack,pack_into
import subprocess
import sys
from unittest.mock import patch

from column_fps1432 import MASTER, MESEN
from prepare_fps1434 import OUT, BASE
from scroll_fps1433 import fixture, Trial, layout, play, packet_rows
from replay_fps1432 import video


def samples():
    m=Trial(BASE,'debug',layout(BASE,'debug'))
    original=video.upload
    cases=[]
    def observe(tx,bank,*args):
        old=bytes(bank[1])
        ret=original(tx,bank,*args)
        rows=sorted(packet_rows(tx))
        if len(rows)==28:
            new=bytes(bank[1])
            diff=[i for i in range(0,4096,2) if old[i:i+2]!=new[i:i+2]]
            assert sorted({i//64 for i in diff})==rows
            cols=sorted({i%64 for i in diff})
            assert len(cols) in (1,2)
            wire=sum(len(q) for q in tx if q[0]==225 and q[2]==2)
            cases.append((name,old,new,rows,cols,wire))
        return ret
    with patch.object(video,'upload',observe):
        for name,frames in fixture().items():
            play(m,0x84,frames)
    return cases


def chunks(rows):
    for i,r in enumerate(rows):
        if not i or r!=rows[i-1]+1:start=r
        if i+1==len(rows) or rows[i+1]!=r+1:yield start,r-start+1


def compare(case,out,mirror=False):
    name,old,new,rows,cols,wire=case
    code=bytearray.fromhex('78 18 fb c2 10 a2 ff 1f 9a e2 20')
    data=bytearray()
    def write(addr,value):
        code.extend(pack('<BBBH',0xa9,value,0x8d,addr))
    def word(addr,value):
        code.extend(pack('<BHBH',0xa2,value,0x8e,addr))
    def dma(dst,b,phase=None):
        ptr=0xa000+len(data)
        if mirror and not phase:
            # The linear receiver can update its backing store with DMA.
            word(0x2181,0x2000+dst)
            write(0x2183,0)
            word(0x4310,0x8000)
            word(0x4312,ptr)
            write(0x4314,0)
            word(0x4315,len(b))
            write(0x420b,2)
        if mirror and phase:
            # Scatter the packed words into the same target WRAM mirror.
            # AXY16, X follows destination, Y walks packed source (+2).
            code.extend(pack('<BBBH',0xc2,0x20,0xa2,dst))
            code.extend(pack('<BH',0xa0,0))
            loop=len(code)
            code.extend(pack('<BH',0xb9,ptr))               # LDA abs,Y
            code.extend(bytes.fromhex('9f 00 20 7e 8a 18 69 40 00 aa c8 c8'))
            code.extend(pack('<BH',0xc0,len(b)))
            code.extend(pack('<Bb',0x90,loop-len(code)-2))
            code.extend(bytes.fromhex('e2 20'))

        word(0x2116,dst//2)
        word(0x4302,0xa000+len(data))
        word(0x4305,len(b))
        write(0x420b,1)
        data.extend(b)
    write(0x4200,0)
    write(0x2100,128)
    word(0x4300,0x1801)
    write(0x4304,0)
    for phase in (0,1):
        write(0x2115,128)
        dma(0,old)
        write(0x1f00,phase*2)
        write(0x2115,128+phase)   # increment by 1 or 32 words on high byte
        for first,n in chunks(rows):
            if not phase:
                dma(64*first,new[64*first:64*(first+n)],phase)
            else:
                for col in cols:
                    dma(64*first+col,b''.join(new[64*r+col:64*r+col+2] for r in range(first,first+n)),phase)
        write(0x2115,128)
        write(0x1f00,phase*2+1)
    code.extend(bytes.fromhex('80 fe'))
    assert len(code)<8192 and len(data)<0x5fc0
    cart=bytearray(32768)
    cart[:len(code)]=code
    cart[8192:8192+len(data)]=data
    cart[0x7fc0:0x7fd5]=b'NES ROW COLUMN DMA   '
    cart[0x7fd5:0x7fdc]=bytes([0x20,0,5,0,1,0,0])
    pack_into('<HH',cart,0x7fdc,0xffff,0)
    pack_into('<H',cart,0x7ffc,0x8000)
    out.mkdir()
    short=ctypes.create_unicode_buffer(32768)
    assert 0<ctypes.windll.kernel32.GetShortPathNameW(str(out.resolve()),short,len(short))<len(short)
    folder=Path(short.value)
    rom=folder/'bench.sfc'
    rom.write_bytes(cart)
    lua=folder/'run.lua'
    lua.write_text('local mirror='+str(mirror).lower()+'\nlocal dir='+json.dumps(folder.as_posix())+'\n'+r'''
local f=assert(io.open(dir..'/ticks','w'))
local n=0
emu.addMemoryCallback(function(a,v)
 assert(n==v)
 f:write(emu.getState().masterClock,'\n')
 if v%2==1 then
  local data={}
  for i=0,4095 do data[#data+1]=string.char(emu.read(i,emu.memType.snesVideoRam)) end
  if mirror then
   for i=0,4095 do assert(string.char(emu.read(8192+i,emu.memType.snesWorkRam))==data[i+1]) end
  end
  local o=assert(io.open(dir..'/'..v..'.bin','wb'))
  o:write(table.concat(data)); o:close()
 end
 n=n+1
 if n==4 then f:close(); emu.stop(0) end
end,emu.callbackType.write,0x1f00)
emu.addEventCallback(function()assert(emu.getState().frameCount<8)end,emu.eventType.endFrame)
''')
    with (out/'run.log').open('wb') as log:
        subprocess.run([MESEN,'--testRunner',lua,rom,'--timeout=10','--doNotSaveSettings','--enableStdout',
                        '--debug.scriptWindow.allowIoOsAccess=true'],cwd=folder,stdout=log,stderr=subprocess.STDOUT,
                        timeout=45,check=True,creationflags=subprocess.CREATE_NO_WINDOW,
                        env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'))
    assert (out/'1.bin').read_bytes()==new==(out/'3.bin').read_bytes()
    a,b,c,d=map(int,(out/'ticks').read_text().split())
    return dict(scene=name,columns=len(cols),segments=len(list(chunks(rows))),old_spi_B=wire,
                row_B=len(rows)*64,column_B=len(rows)*len(cols)*2,
                row_us=round((b-a)*1e6/MASTER,3),column_us=round((d-c)*1e6/MASTER,3))


if __name__=='__main__':
    dest=OUT/sys.argv[1]
    dest.mkdir()
    records=[]
    for i,case in enumerate(samples()):
        result=compare(case,dest/str(i),"--mirror" in sys.argv)
        print(result,flush=True)
        records.append(result)
    (dest/'result.json').write_text(json.dumps(dict(runs=records,
        mirror='--mirror' in sys.argv,scope='Mesen SNES CPU, forced blank, prepacked LoROM input. No SPI, validation or ACK.'),indent=2)+'\n')
