# SPDX-License-Identifier: MIT
"""Synthetic layout history: exercise stale BG1SC return on a single RAW line.

Use two simulated previous captures followed by the real restored Cat
input, including its unmodified source pixels, tiles and sprite OAM.
On the final RAW to HUD transition, supply only the other bank number
to CH2. Leave the validated payload, OAM, map and WRAM unchanged.

  python -Bu tools/receiver1458_bank.py catrun1 1
  python -Bu tools/receiver1458_bank.py catrun1 1 --aligned
Replace catrun1 with cat for the paused state.
"""
import struct,sys,json
from unittest.mock import patch
from receiver1458_slots import client,source,rx,ref,dump,lua as control,OUT
from receiver1458_shift import rgb
import numpy as np


def flat(sample,previous):
    parts,pattern,pixels=sample
    p=[list(a) for a in parts]
    y,=[i for i,v in enumerate(parts[4]) if v>>49&1]
    color=p[5][0]
    assert len(p[7])==256 and len(set(p[7]))>1
    p[7]=[color]*256
    if previous:
        # Move coarse Y by one without changing rendered content. The
        # original rows/patterns remain independent; only ring placement
        # changes in the planner on the following flat presentation.
        p[4]=[v if v>>49&1 else ((v&~0x3e0)|((v-32)&0x3e0)) for v in p[4]]
    return p,pattern,pixels[:256*y]+bytes([color])*256+pixels[256*(y+1):]


def prepare(key,previous,folder):
    arm=OUT.parent/folder
    sample=source.frame('cat',key)
    frames=[flat(sample,previous),flat(sample,False),sample]
    def linked(mode):return source.linked(arm,mode,'cat',key,frames[0],frames=frames)
    feed,output,digest=linked('release')
    assert linked('debug')==(feed,output,digest)
    lut=struct.unpack('<64H',rx.cpu.video.palette())
    rgb_lut=[bytes((c<<3)|(c>>2) for c in ((word>>shift)&31 for shift in (0,5,10))) for word in lut]
    poses=[b''.join(rgb_lut[x] for x in f[2]) for f in frames]
    return feed,output,digest,poses


def lua(path,test):
    case,dual,folder=test
    n=2 if dual else 1
    data=control(path,(n,0,254,60,True))
    data=data.replace('channels==1 and 14 or 30','gen<3 and (channels==1 and 2 or 18) or (channels==1 and 14 or 30)')
    data=data.replace('local admitted=false',"""
local admitted=false
emu.addMemoryCallback(function(a,v)
 if shown and gen==3 then
  local st=emu.getState()
  record(st,'bankRead',v)
  if """+('true' if case else 'false')+""" and v==0x31 then return 0x51 end
 end
end,emu.callbackType.read,0x7f6a33)
emu.addMemoryCallback(function(a,v)
 if shown and gen==3 then
  local st=emu.getState()
  record(st,'bankWrite',st['ppu.scanline']*256+v)
 end
end,emu.callbackType.write,0x2107)
""")
    return data


def verify(path,variant,program,feed,output,digest,test,poses):
    case,dual,folder=test
    for g in [1,2,3]:
        assert (path/f'{g}.wram').read_bytes()==(path/f'{g}.vram').read_bytes()==output[g-1][0]
        assert (path/f'{g}.scroll').read_bytes()[:len(output[g-1][1])]==output[g-1][1]
        assert (path/f'{g}.oam').read_bytes()==output[g-1][2]
        if g<3 or not case:
            assert (path/f'{g}.rgb').read_bytes()[7*768:231*768]==poses[g-1],g
    assert (path/'3.peer').read_bytes()==output[1][0]
    events=[line.split(',') for line in (path/'events.csv').read_text().splitlines()]
    assert len([i for i in events if i[1]=='ack'])==len(feed.splitlines())
    writes=[divmod(int(v),256) for t,k,v in events if k=='bankWrite']
    print(variant,writes,flush=True)
    assert writes==[(0,49),(127,49),(167,56),(168,81 if case else 49)]+([(169,49)] if folder=='repeat' else [])
    assert [int(v) for _,k,v in events if k=='bankRead']==[49]
    return dict(program=client.digest(program),packets=client.digest(feed),bg1sc=writes,
                source=digest,rgb=client.digest((path/'3.rgb').read_bytes()))


def run(key,previous,folder):
    aligned=folder!='candidate'
    args=prepare(key,previous,folder)
    rows=[list(ref.rows(o[1])) for o in args[1]]
    delta=((rows[1][-1][3]-rows[2][-1][3]+256)%512-256,
           (rows[1][-1][4]-rows[2][-1][4]+128)%256-128)
    print(key,rows,delta,flush=True)
    dest=OUT/'mn4'/(f'bank-{key}-{previous}'+('-'+folder if aligned else ''))
    records={}
    for dual in [0,1]:
        data=client.program('mn4',raw=True) if dual else client.prior('mn4')[1]
        program=dump(dest/str(dual),data)
        with patch.object(rx,'lua',lua),patch.object(rx.c,'PROGRAM',program),patch.object(rx,'verify',verify):
            for case in [0,1]:
                name=f'{dual}{case}'
                records[name]=rx.invoke(program.parent/name,name,*args[:3],(case,dual,folder),args[3])
    for s in ['0','1']:assert records['0'+s]['rgb']==records['1'+s]['rgb']
    normal=rgb(dest/'0/00/3.rgb')
    changed=rgb(dest/'0/01/3.rgb')
    y,x=np.nonzero(normal!=changed)
    dx,dy=delta
    print('errors',len(y),flush=True)
    row=rows[2][-2][1]
    assert dx<=0 and dy>=0
    a=normal[row:224-dy,-dx:]
    b=changed[row+dy:,:256+dx]
    diff=b!=normal[row+dy:,:256+dx]
    fit=dict(shift=delta,count=len(y),first=int(y.min()) if len(y) else None,last=int(y.max()) if len(y) else None,
             matched=int(((a==b)&diff).sum()),overlap=int(diff.sum()))
    print(fit,flush=True)
    assert delta==((0,0) if aligned else (-40,8*previous))
    if aligned:
        reference=json.loads((dest.with_name(f'bank-{key}-{previous}')/'summary.json').read_bytes())
        assert reference['tests']['00']['rgb']==records['10']['rgb']
        assert reference['tests']['00']['source']==records['10']['source']
        assert len(y)==0<reference['fit']['count']
    else:assert int(y.min())==row
    (dest/'summary.json').write_text(json.dumps(dict(synthetic=True,arm=folder,aligned=aligned,slot=key,rows=rows,tests=records,fit=fit),indent=2)+'\n')


if __name__=='__main__':
    folder='repeat' if '--repeat' in sys.argv else 'aligned' if '--aligned' in sys.argv else 'candidate'
    run(sys.argv[1],int(sys.argv[2]),folder)
