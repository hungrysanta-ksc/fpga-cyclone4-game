# SPDX-License-Identifier: MIT
"""Replay the 5106b981 1a slot in Mesen and log town pressure points.

Run this tool with no arguments, then path1454_scene.py, path1454_scan.py
and path1454_fields.py with base and candidate in turn. The two reference
motions require the 1452/1453 pin captures. Run path1454_rtl.ps1 only through
the existing FLOAT wrapper after board_cart1454 has created jbr/share/jbk.
Keep ROM, save, raw captures and reference frames outside the repository.
"""
from hashlib import sha256
from collections import Counter,defaultdict
import sys,json
import town1452 as seed

OUT=seed.OUT.parents[1]/'nes-window1454/path'

def inputs():
    return """
emu.addEventCallback(function()
 if not restored then return end
 local f=frame%1200
 local up=(f>=8 and f<135) or (f>=820 and f<885)
 local down=(f>=525 and f<595) or (f>=1070 and f<1180)
 local left=(f>=600 and f<705)
 local right=(f>=710 and f<815)
 local active=(f>=136 and f<475) or (f>=890 and f<1020)
 local back=(f>=475 and f<525) or (f>=1020 and f<1070)
 emu.setInput({up=up,left=left,down=down,right=right,a=active and f%12<3,b=back and f%10<3},0)
end,emu.eventType.inputPolled)
"""


def run(n):
    seed.ref.ROOT=OUT
    d=OUT/'tests/nes-functional';d.mkdir(exist_ok=True,parents=True)
    control="""local out=assert(io.open(@OUT@,"wb"))
"""+seed.story()+r"""
local frame=0
local write=0
local ex=0
local pp=0
local function event(a,v)
 if not restored then return end
 if a>=0x6000 then write=write+1;return end
 if a>=0x5c00 then ex=ex+1 end
 if a>=0x2000 and a<0x4000 then
   a=0x2000+(a%8)
   if a==0x2004 then return end
 end
 local s=emu.getState()
 local row=s['ppu.scanline']
 if a==0x2007 then
   local addr=s['ppu.videoRamAddr']&0x3fff
   if addr>=0x2000 then pp=pp+1 end
   a=0x10000+addr
 end
 out:write(string.format('%d %d %d %04x %02x\n',frame,row,s['ppu.cycle'],a,v))
end
emu.addMemoryCallback(event,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(event,emu.callbackType.write,0x5000,0x5206)
emu.addMemoryCallback(event,emu.callbackType.write,0x5c00,0x7fff)
"""+inputs()+r"""
emu.addEventCallback(function()
 if not restored then return end
 local s=emu.getState()
 out:write(string.format('END %d %d %d %d %d %d\n',frame,s['cpu.sp'],write,ex,pp,s['cpu.pc']))
 frame=frame+1;write=0;ex=0;pp=0
 if frame==2 or frame%60==0 or frame==136 then
   local png=emu.takeScreenshot();out:write('PICTURE '..frame..' '..#png..' ',png)
 end
 if frame==@N@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (d/'path.lua').write_text(control)
    raw=seed.ref.run_script('path'+str(n),seed.rom('jbk'),'path',OUT,disable_db=True,HEX=seed.slot().hex(),N=n)
    assert not raw.startswith(b'FAIL'),raw[:150]
    entries=raw.split(b'PICTURE ')
    text=bytearray(entries.pop(0))
    for v in entries:
        i,n,d=v.split(b' ',2)
        (OUT/(i.decode()+'.png')).write_bytes(d[:int(n)])
        text+=d[int(n):]
    (OUT/'events.txt').write_bytes(text)
    analyze()


def analyze():
    maxat={}
    values=defaultdict(set)
    stats=[]
    byframe=defaultdict(Counter)
    for line in (OUT/'events.txt').read_text().splitlines():
        if line.startswith('END'):
            f,sp,writes,ex,nt,pc=map(int,line.split()[1:])
            stats.append(dict(frame=f,sp=sp,writes=writes,ex=ex,nt=nt,pc=pc,**byframe[f]))
            continue
        f,y,d,a,v=line.split()
        f,y,d,a,v=int(f),int(y),int(d),int(a,16),int(v,16)
        k=('vram' if a>=73728 else 'chr' if a>=65536 else 'exram' if a>=0x5c00 else 'ram_select' if a==0x5113 else 'prg' if 0x5114<=a<=0x5117 else
           'page' if 0x5120<=a<=0x512b else 'scroll' if a==0x2005 else 'misc')
        if a<0x5c00:values[hex(a)].add(v)
        byframe[f][k]+=1
        if 0<=y<240:byframe[f]['visible_'+k]+=1
    for k in sorted(set().union(*(r.keys() for r in stats))-{'frame','pc','hi','sp'}):
        val=max(x.get(k,0) for x in stats)
        who=[x['frame'] for x in stats if x.get(k,0)==val]
        maxat[k]=(val,len(who),who[:6])
    counters=Counter(r['sp'] for r in stats)
    print('SP',min(counters),max(counters),counters[253])
    print('metrics',maxat)
    print('mapper',[(k,len(v)) for k,v in values.items() if k.startswith('0x5')])
    facts=dict(frames=len(stats),slot=sha256(seed.slot()).hexdigest(),pressure=maxat,frame_sp=dict(counters),
               registers={k:sorted(v) for k,v in values.items() if k.startswith('0x5')})
    (OUT/'pressure.json').write_text(json.dumps(facts,indent=2)+'\n')
    (OUT/'stats.json').write_text(json.dumps(stats))

if __name__=='__main__':run(int(sys.argv[1]) if len(sys.argv)>1 else 3600)
