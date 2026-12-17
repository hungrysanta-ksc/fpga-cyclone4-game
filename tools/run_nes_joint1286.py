# SPDX-License-Identifier: MIT
"""Reuse the 1285 receiver, controls and timing probes with new ARM links."""
import sys
from unittest.mock import patch
import run_nes_joint1285 as old
from stage_nes_joint1286 import ROOT,PREV
from receiver_nes_joint1285 import GATE


def duplicate(folder,src,board):
    # Keep the same corrupt bit (BG 87) as 1285 even if the 944 B run
    # splits. Match the actual half-open op7 range containing that slot.
    from pathlib import Path
    import csv
    from stage_nes_joint1278 import once
    test=old.prev.old.test
    read=Path.read_text
    hit="pb(0)==7 and pw(8)==10 and pb(1)==0 and pw(10)<=87*16 and pw(10)+pw(14)>87*16"
    def inject(path,*args,**kw):
        body=read(path,*args,**kw)
        if path.name!='nes_joint1276.lua':return body
        guard="assert(pb(0)~=7 or claimed,'early bulk ACK')"
        body=once(body,guard,f"""if {hit} then
  assert(ack[1]==0xe0 and not claimed and reads==0,'unexpected tile receipt')
 else {guard} end""")
        key="record(st,'head',pb(0))"
        return once(body,key,key+f"""
 if {hit} then
  local addr=0x1280+10
  local m=emu.memType.snesWorkRam
  local b=emu.read(addr,m)
  assert(b<128)
  emu.write(addr,b+128,m)
  record(st,'run87',pw(10)..'/'..pw(14))
  record(st,'duplicate',87)
 end""")
    with patch.object(Path,'read_text',inject),patch.object(test,'BOARD',board),patch.object(test,'Timed',old.prev.old.ClockedGuard):
        try:test.run(folder,src,'release',24,10,title=True,driver=old.prev.old.profile77,version=1278)
        except AssertionError as ex:
            g,t,ack,head=ex.args[0]
            assert g==10 and ack.startswith('e007') and head.startswith('0700')
        else:raise AssertionError('duplicate did not reject')
    bus=list(csv.reader((folder/'cpu.csv').read_text().splitlines()))
    i=next(i for i,e in enumerate(bus) if e[4:]==['duplicate','87'])
    assert bus[-1][4:]==['ack',ack]
    assert not any(e[4] in ('consume','ppu','dma') for e in bus[i:])
    assert len((folder/'records.jsonl').read_text().splitlines())==9

def main(trial,mode,part):
    src=ROOT/trial/'row/literal/paced/merge/B03'
    board=PREV/GATE
    old.prev.old.CHECK=old.prev.old.CHECK.replace('pb(0)==9 or','pb(0)==2 or pb(0)==9 or')
    folder=ROOT/(trial+part)
    if mode=='duplicate':return duplicate(folder,src,board)
    if mode=='mismatch':return old.prev.mismatch(folder,src,board)
    if mode=='queued':return old.pending_stop(folder,board,src)
    if mode=='idle':
        with patch.object(old.prev.old.test,'Timed',old.prev.old.ClockedGuard):
            return old.prev.old.preclaim(folder,board,src)
    if mode=='held':
        import stop_nes_joint1280 as stop
        with patch.object(stop,'PREV',src.parent),patch.object(stop,'CHECK',old.prev.old.CHECK), \
             patch.object(stop.test,'Timed',old.prev.old.ClockedGuard):
            return stop.main(folder,board,oam_gen=20,extra=((2,9),),fill_gen=15)
    if mode in ('release','debug','guard','fault'):
        if mode in ('guard','fault'):part=trial+part
        with patch.object(old.prev.old,'ROOT',ROOT),patch.object(old.prev.old,'Trace',old.prev.Trace):
            return old.prev.old.main(trial,mode,part,src,board)
    raise ValueError(mode)

if __name__=='__main__':main(*sys.argv[1:4])
