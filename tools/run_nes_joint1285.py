# SPDX-License-Identifier: MIT
"""Use the same DWT and bus model as 1284."""
import sys
from unittest.mock import patch
from receiver_nes_joint1285 import ROOT, ARM, BASE
from receiver_nes_joint1284 import ROOT as OLD
from run_nes_joint1283 import pending_stop, prev

from run_nes_joint1284 import duplicate

def main(trial,mode,part):
    arm,client=trial.split('+')
    src=ARM/arm/'paced/merge/B03'
    if arm!='literal':src=OLD/arm/'literal/paced/merge/B03'
    board=(BASE if client=='page02' else ROOT)/client
    if client!='page02':
        prev.old.CHECK=prev.old.CHECK.replace('pb(0)==9 or','pb(0)==2 or pb(0)==9 or')
    prev.old.CHECK+="""
heldAt(0x7e31de,function()
 record(emu.getState(),'raw',emu.read(0x78,emu.memType.snesWorkRam)..'/'..emu.read(0x1240,emu.memType.snesWorkRam))
end)
heldAt(0x7e2c45,function()
 record(emu.getState(),'budget',(emu.read(0x1256,emu.memType.snesWorkRam)+256*emu.read(0x1257,emu.memType.snesWorkRam))..'/'..emu.read(0x14d8,emu.memType.snesWorkRam))
end)
"""
    if part.endswith('probe'):
        prev.old.CHECK+="""
local function w85(i)
 return emu.read(i,emu.memType.snesWorkRam)+256*emu.read(i+1,emu.memType.snesWorkRam)
end
heldAt(0x7e2e7c,function()
 local first,last=w85(0x1252),w85(0x1250)
 assert(first<last and first%8==0 and last%8==0)
 local sizes={}
 for off=first,last-8,8 do
  local base=0x4000+off
  sizes[#sizes+1]=string.format('%04x:%d',w85(base)%32768,w85(base+4))
 end
 record(emu.getState(),'candidates',table.concat(sizes,'/'))
end)
heldAt(0x7e370c,function()
 record(emu.getState(),'retire',(srcLow+256*srcHigh)%32768)
end)
"""
    if part.endswith('group'):
        prev.old.CHECK+="""
local function wgroup(i)
 return emu.read(i,emu.memType.snesWorkRam)+256*emu.read(i+1,emu.memType.snesWorkRam)
end
for _,pc in ipairs({0x2b0c,0x2b89,0x38ec,0x38f8,0x3902,0x390a,0x3927,0x393a}) do
 heldAt(0x7e0000+pc,function()
  local x=wgroup(0x1252)
  record(emu.getState(),'group',string.format('%04x:%d:%d:%d:%d',pc,wgroup(0x1256),x,wgroup(0x3d00),wgroup(0x4004+x)))
 end)
end
"""
    if mode=='duplicate':return duplicate(ROOT/part,src,board)
    if mode=='mismatch':return prev.mismatch(ROOT/part,src,board)
    if mode=='queued':return pending_stop(ROOT/part,board,src)
    if mode=='idle':
        with patch.object(prev.old.test,'Timed',prev.old.ClockedGuard):
            return prev.old.preclaim(ROOT/part,board,src)
    if mode=='held':
        import stop_nes_joint1280 as stop
        run=stop.test.run
        def invoke(folder,*args,**kw):
            if arm=='row' or folder.name.startswith(('op9','op2')):
                with patch.object(stop.test,'Timed',prev.old.ClockedGuard):
                    return run(folder,*args,**kw)
            return run(folder,*args,**kw)
        with patch.object(stop,'PREV',src.parent),patch.object(stop,'CHECK',prev.old.CHECK),patch.object(stop.test,'run',invoke):
            return stop.main(ROOT/part,board,oam_gen=20,extra=((2,9),),fill_gen=15 if arm=='row' else 2)
    with patch.object(prev.old,'ROOT',ROOT),patch.object(prev.old,'Trace',prev.Trace):
        prev.old.main(trial,mode,part,src,board)

if __name__=='__main__':main(*sys.argv[1:4])
