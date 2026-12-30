# SPDX-License-Identifier: MIT
"""Probe single and combined HDMA register failures on an already ACKed RAW scene."""
from unittest.mock import patch
import sys,json
from receiver1458_slots import client,OUT,source,rx,ref,dump,lua as control
from receiver1458_shift import rgb
import numpy as np


def actions(rows):
    """CH1 scroll, CH2 BGMODE/BG1SC, CH3 TM. All MMIO reads are monitored."""
    raw=[i for i,r in enumerate(rows) if r[3]==0 and r[4]==1023-r[1]]
    assert len(raw)==1
    idx=raw[0]
    cut=rows[idx][1]
    assert 127<cut<220 and rows[idx][2]==1
    before=rows[idx-1][3:]
    line=rows[idx][3:]
    after=rows[idx+1][3:]
    assert rows[idx+2][3:]==after
    candidates={'healthy':[]}
    for mask in range(1,8):
        for start in [0,1]:
            y=cut+start
            edits=[]
            for bit,a in [(1,0x6500+rows[idx][0]),(2,0x6a2b),(4,0x6acd)]:
                if mask&bit:edits.append((a+start*5,y-1,0))
            candidates[f'end{mask}_{start}']=edits
    import struct
    for key,old in [('previous',before),('raw',line)]:
        prev=struct.pack('<HH',*old)
        new=struct.pack('<HH',*after)
        for mask in range(1,16):
            changes=[i for i in range(4) if mask>>i&1 and new[i]!=prev[i]]
            if sum(1<<i for i in changes)!=mask:continue
            for repeat in [1,2]:
                edits=[]
                for n in range(repeat):
                    y=cut+1+n
                    a=0x6500+rows[idx+1+n][0]
                    edits.extend((a+1+i,y,prev[i]) for i in changes)
                candidates[f'{key}{mask}_{repeat}']=edits
    for key,h,v in [('mode',3,49),('map',0,56),('bank',0,81)]:
        candidates[key]=[(0x6a31,cut+1,h),(0x6a33,cut+1,v)]
    return candidates


def genlua(path,test):
    code=control(path,(1,0,test['cut'],test['offset'],True))
    cases=['{'+','.join(f'[{a}]={{{y},{v}}}' for a,y,v in arr)+'}' for arr in test['cases'].values()]
    script="""
local cases={"""+','.join(cases)+"""}
local trial=1
emu.addMemoryCallback(function(a,v)
 if gen==3 and shown then
  local edit=cases[trial][a&65535]
  if edit then
   local st=emu.getState()
   if st['ppu.scanline']==edit[1] then
    record(st,'hit',trial)
    return edit[2]
   end
  end
 end
end,emu.callbackType.read,0x7f6500,0x7f6aff)
"""
    code=code.replace('local function receipt(status)',script+'local function receipt(status)')
    code=code.replace("  local f=open(gen..'.rgb','wb')","  local f=open((gen==3 and 'case'..trial or gen)..'.rgb','wb')")
    code=code.replace('f:close();shown=nil',"""f:close()
  if gen==3 and trial<#cases then
   trial=trial+1
   seen=0
   shown=st.frameCount
  else
   shown=nil
  end""")
    return code


def verify(path,variant,program,feed,output,digest,test,poses):
    assert all((path/f'{g}.wram').read_bytes()==(path/f'{g}.vram').read_bytes()==output[g-1][0] for g in (1,2,3))
    assert (path/'case1.rgb').read_bytes()[7*768:231*768]==poses[-1]
    events=[line.split(',') for line in (path/'events.csv').read_text().splitlines()]
    assert len([i for i in events if i[1]=='ack'])==len(feed.splitlines())
    hits=[int(i[2]) for i in events if i[1]=='hit']
    base=rgb(path/'case1.rgb')
    records={}
    for n,(key,actions) in enumerate(test['cases'].items(),1):
        assert hits.count(n)==len(actions),(n,key,hits)
        img=rgb(path/f'case{n}.rgb')
        diff=img!=base
        y,x=np.nonzero(diff)
        record=dict(actions=actions,changed=len(y))
        if len(y):
            record.update(y=[int(y.min()),int(y.max())])
            # Use the same comparison as the stale-bank control.
            # Only compare the jointly visible overlap, after y167.
            row=test['cut']
            a=base[row:216,40:]
            b=img[row+8:,:216]
            changed=b!=base[row+8:,:216]
            record['matched']=int(((a==b)&changed).sum())
            record['overlap']=int(changed.sum())
        records[key]=record
        print(n,key,record,flush=True)
    # The other map contains exactly the same ordinary rows here.
    # An isolated bank switch is harmless without a layout change.
    assert records['bank']['changed']==0 and records['end1_0']['changed']
    assert all(v['overlap']<2000 or v['matched']<v['overlap']*0.8
               for v in records.values() if 'overlap' in v)
    result=dict(program=client.digest(program),feed=client.digest(feed),scene=digest,cases=records)
    (path/'summary.json').write_text(json.dumps(result,indent=2)+'\n')


def run(slot):
    arm=OUT.parent/'candidate'
    feed,output,digest,poses=source.inputs(arm,'cat',slot)
    rows=list(ref.rows(output[0][1]))
    off,y,*_=rows[-2]
    dest=OUT/'mn4'/('faults'+slot)
    program=dump(dest,client.prior('mn4')[1])
    with patch.object(rx,'lua',genlua),patch.object(rx.c,'PROGRAM',program),patch.object(rx,'verify',verify):
        rx.invoke(dest/'run','inject',feed,output,digest,dict(cut=y,offset=off,cases=actions(rows)),poses)


if __name__=='__main__':run(sys.argv[1])
