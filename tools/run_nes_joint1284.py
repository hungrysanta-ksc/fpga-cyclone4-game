# SPDX-License-Identifier: MIT
"""Use the same DWT and bus model as 1283."""
import sys
from unittest.mock import patch
from receiver_nes_joint1284 import ROOT, ARM
from run_nes_joint1283 import pending_stop, prev

def duplicate(folder,src,board):
    """Inject a duplicate in the final aligned byte of the large BG transfer."""
    import csv
    from pathlib import Path
    from stage_nes_joint1278 import once
    test=prev.old.test
    read=Path.read_text
    def inject(path,*args,**kw):
        body=read(path,*args,**kw)
        if path.name!='nes_joint1276.lua':return body
        # The normal success-only bus monitor expects a consumed tile.
        # This injected error must instead fail before even the first read.
        body=once(body,"assert(pb(0)~=7 or claimed,'early bulk ACK')",
                  """if pb(0)==7 and pw(8)==10 and pw(14)==944 then
  assert(ack[1]==0xe0 and not claimed and reads==0,'unexpected tile receipt')
 else assert(pb(0)~=7 or claimed,'early bulk ACK') end""")
        key="record(st,'head',pb(0))"
        return once(body,key,key+"""
 if pb(0)==7 and pw(8)==10 and pw(14)==944 then
  assert(pb(1)==0 and pw(10)==464)
  local addr=0x1280+10
  local m=emu.memType.snesWorkRam
  assert(emu.read(addr,m)==0)
  emu.write(addr,128,m)
  record(st,'duplicate',87)
 end""")
    with patch.object(Path,'read_text',inject),patch.object(test,'BOARD',board),patch.object(test,'Timed',prev.old.ClockedGuard):
        try:test.run(folder,src,'release',24,10,title=True,driver=prev.old.profile77,version=1278)
        except AssertionError as ex:
            g,t,ack,head=ex.args[0]
            assert g==10 and ack.startswith('e007') and head.startswith('0700')
        else:raise AssertionError('overlap accepted')
    bus=list(csv.reader((folder/'cpu.csv').read_text().splitlines()))
    i=next(i for i,e in enumerate(bus) if e[4:]==['duplicate','87'])
    assert bus[-1][4:]==['ack',ack]
    assert not any(e[4] in ('consume','ppu','dma') for e in bus[i:])
    assert len((folder/'records.jsonl').read_text().splitlines())==9

def main(trial,mode,part):
    arm,client=trial.split('+')
    src=ARM/arm/'paced/merge/B03'
    if arm!='literal':src=ROOT/arm/'literal/paced/merge/B03'
    from receiver_nes_joint1284 import BASE
    board=(BASE if client=='page02' else ROOT)/client
    if 'owned' in client or 'table' in client:
        prev.old.CHECK=prev.old.CHECK.replace('pb(0)==9 or','pb(0)==2 or pb(0)==9 or')
    prev.old.CHECK+="""
heldAt(0x7e31de,function()
 record(emu.getState(),'raw',emu.read(0x78,emu.memType.snesWorkRam)..'/'..emu.read(0x1240,emu.memType.snesWorkRam))
end)
heldAt(0x7e2c45,function()
 record(emu.getState(),'budget',(emu.read(0x1256,emu.memType.snesWorkRam)+256*emu.read(0x1257,emu.memType.snesWorkRam))..'/'..emu.read(0x14d8,emu.memType.snesWorkRam))
end)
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
