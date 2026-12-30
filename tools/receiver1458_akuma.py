# SPDX-License-Identifier: MIT
"""VRC6 test for a stale map selection on return from a RAW line.

Use the actual supplied unaltered Akumajou pose before and after
a synthetic layout variation. A blank upper line and the clipped
33rd cell induce the alternate planner path in the middle generation.
The PPU picture should remain identical.
"""
import struct,sys,json
from unittest.mock import patch
from receiver1458_slots import client,source,rx,ref,dump,lua as control,OUT
from receiver1458_shift import rgb
import numpy as np


def prepare(folder):
    arm=OUT.parent/folder
    sample=source.frame('akuma','akuma')
    parts,pattern,img=sample
    p=[list(a) for a in parts]
    assert not p[3] and p[1][0]==4 and p[0][:33]==[4096]*33
    p[1][0]=0
    p[3]=[(4096<<19)|(32<<6)]
    frames=[sample,(p,pattern,img),sample]
    def linked(mode):return source.linked(arm,mode,'akuma','akuma',sample,frames=frames)
    feed,output,digest=linked('release')
    assert linked('debug')==(feed,output,digest)
    lut=struct.unpack('<64H',rx.cpu.video.palette())
    rgb_lut=[bytes((c<<3)|(c>>2) for c in ((word>>shift)&31 for shift in (0,5,10))) for word in lut]
    poses=[b''.join(rgb_lut[x] for x in f[2]) for f in frames]
    return feed,output,digest,poses


def lua(path,test):
    case=test
    data=control(path,(2,0,254,60,True))
    data=data.replace('local admitted=false',"""
local admitted=false
emu.addMemoryCallback(function(a,v)
 if shown and gen==3 and a==(regs[0x4322]+256*regs[0x4323]+65536*regs[0x4324]+23) then
  local st=emu.getState()
  record(st,'bankRead',v)
  if """+('true' if case else 'false')+""" and v==0x31 then return 0x51 end
 end
end,emu.callbackType.read,0x7f6500,0x7f7fff)
emu.addMemoryCallback(function(a,v)
 if shown and gen==3 then
  local st=emu.getState()
  record(st,'bankWrite',st['ppu.scanline']*256+v)
 end
end,emu.callbackType.write,0x2107)
""")
    return data


def verify(path,variant,program,feed,output,digest,case,poses):
    for g in [1,2,3]:
        assert (path/f'{g}.wram').read_bytes()==(path/f'{g}.vram').read_bytes()==output[g-1][0]
        assert (path/f'{g}.scroll').read_bytes()[:len(output[g-1][1])]==output[g-1][1]
        assert (path/f'{g}.oam').read_bytes()==output[g-1][2]
        pixels=(path/f'{g}.rgb').read_bytes()[7*768:231*768]
        if g<3 or not case:
            print(g,'errors',sum(pixels[i:i+3]!=poses[g-1][i:i+3] for i in range(0,len(pixels),3)),flush=True)
            assert pixels==poses[g-1],g
    assert (path/'3.peer').read_bytes()==output[1][0]
    events=[line.split(',') for line in (path/'events.csv').read_text().splitlines()]
    assert len([i for i in events if i[1]=='ack'])==len(feed.splitlines())
    writes=[divmod(int(v),256) for t,k,v in events if k=='bankWrite']
    print(variant,writes,flush=True)
    assert writes[4]==(48,81 if case else 49)
    return dict(program=client.digest(program),packets=client.digest(feed),bg1sc=writes,
                source=digest,rgb=client.digest((path/'3.rgb').read_bytes()))


def run(folder):
    args=prepare(folder)
    rows=[list(ref.rows(o[1])) for o in args[1]]
    print(rows,flush=True)
    dest=OUT/'vrc6'/('bank-'+folder)
    records={}
    program=dump(dest,client.program('vrc6',raw=True))
    with patch.object(rx,'lua',lua),patch.object(rx.c,'PROGRAM',program),patch.object(rx,'verify',verify):
        for case in [0,1]:
            name='inject' if case else 'healthy'
            records[name]=rx.invoke(dest/name,name,*args[:3],case,args[3])
    normal=rgb(dest/'healthy/3.rgb')
    changed=rgb(dest/'inject/3.rgb')
    y,x=np.nonzero(normal!=changed)
    a=normal[48:200]
    b=changed[72:]
    diff=b!=normal[72:]
    fit=dict(shift=[0,24],count=len(y),first=int(y.min()) if len(y) else None,last=int(y.max()) if len(y) else None,
             matched=int(((a==b)&diff).sum()),overlap=int(diff.sum()))
    print(fit,flush=True)
    (dest/'summary.json').write_text(json.dumps(dict(synthetic=True,arm=folder,slot='akuma',rows=rows,tests=records,fit=fit),indent=2)+'\n')


if __name__=='__main__':run(sys.argv[1])
