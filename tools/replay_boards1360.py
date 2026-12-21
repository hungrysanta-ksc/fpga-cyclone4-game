# SPDX-License-Identifier: MIT
import json,struct,zlib,sys
from pathlib import Path
from play_boards1359 import OUT,rom
import probe_surom1085 as ref
T=OUT.parent/'nes-window1360'
def slot(k):
    s=(Path.home()/'Downloads'/f'7cc9c669-60000-1{k}-Castlevani.nsv').read_bytes()
    assert struct.unpack('<9I',s[:36])==(0x5353454e,1,0x7cc9c669,393216,1,22280,5 if k=='a' else 4,zlib.crc32(s[36:]),zlib.crc32(s[:32]))
    return s[36:]
def split_trace():
    """Measure how long the same post-hit scroll split persists in the reference."""
    f=Path("tests/nes-functional/castle1114.lua")
    src=f.read_text().replace('up=@UP@','right=@UP@').replace('field==160','field==310')
    src=src.replace(' if (a&7)==0 then',""" if field>=0 and (a&7)~=7 then
     local st=emu.getState()
     local y=st['ppu.scanline']
     if y>=0 and y<240 then log:write(field,' ',y,' ',st['ppu.cycle'],' ',a&7,' ',v,'\\n') end
     end
     if (a&7)==0 then""").replace("log:write(string.pack('<I4I4I4I4I4',field,count,hash,#snap,#png),snap,png)","")
    (T/f).write_text(src)
    ref.ROOT=T
    raw=ref.run_script('ppu',rom('castle'),'castle1114',T,SLOT=json.dumps(slot('a').hex()),UP='true')
    print("PASS same split values on",check_split(raw),"consecutive reference frames")

def check_split(raw):
    frames={}
    for l in raw.splitlines():
        i,y,x,r,v=map(int,l.split())
        frames.setdefault(i,[]).append((y,x,r,v))
    stable=[(47,6,40),(47,6,88),(47,5,0),(47,5,0),(47,0,176)]
    assert all([(y,r,v) for y,x,r,v in frames[i]]==stable for i in range(67,310))
    return len(range(67,310))

if __name__=='__main__':
    (T/'tests/nes-functional').mkdir(parents=True,exist_ok=True)
    if sys.argv[1:]==['split']:
        split_trace()
        raise SystemExit
    f=Path('tests/nes-functional/castle1114.lua')
    (T/f).write_text(f.read_text().replace('up=@UP@','right=@UP@').replace('field==160','field==360'))
    ref.ROOT=T
    for k in sys.argv[1:]:
        data=slot(k)
        print(k,data[8:13].hex(),flush=True)
        trace=ref.run_script(k,rom('castle'),'castle1114',T,SLOT=json.dumps(data.hex()),UP='true')
        pos=0
        for i in range(360):
            j,n,h,a,b=struct.unpack_from('<5I',trace,pos)
            pos+=20
            assert i==j
            if a:(T/f'{k}{i}.snap').write_bytes(trace[pos:pos+a])
            (T/f'{k}{i}.png').write_bytes(trace[pos+a:pos+a+b])
            pos+=a+b
