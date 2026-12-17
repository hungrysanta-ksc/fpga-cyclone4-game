# SPDX-License-Identifier: MIT
"""1292. Pair the same linked ARM with the reference and accelerated receivers."""
import sys
from unittest.mock import patch
from run_nes_joint1291 import base, WATCH, ROOT as OLD, ARM
from stage_nes_joint1292 import ROOT

WATCH=WATCH.replace('local src1290=0','''local src1290,len1292=0,0
emu.addMemoryCallback(function(a,v)
 if a==0x4305 then len1292=v else len1292=(len1292&255)+256*v end
end,emu.callbackType.write,0x4305,0x4306)''').replace(
 ",'source1290',src1290) end",",'source1290',src1290) src1290=(src1290+len1292)&65535 end")

def links(name):
    variant=name.removeprefix('original_').removeprefix('late_').removeprefix('split_')
    board=(OLD if variant in ('mask','local','rows','tight') else ROOT)/variant
    if name.startswith('split_'):return ROOT/'split',board
    if name.startswith('late_'):return ROOT/'late',board
    return (ARM if name.startswith('original_') else ROOT)/'runs',board

def main(name,mode,part):
    arm,board=links(name)
    if mode=='stop':
        from stop_nes_joint1290 import main as abort
        return abort(root=ROOT/name,arm=arm,board=board,after_map=part=='progress')
    if mode.startswith('early'):
        # Observe PUSH at the status port too. A STOP arriving before the
        # first $6000 poll must not require a read or ACK of the queued head.
        from pathlib import Path
        read=Path.read_text
        def status(file,*args,**kw):
            body=read(file,*args,**kw)
            if file.name!='nes_joint1276.lua':return body
            key=' if a==0x6001 then'
            assert body.count(key)==1
            return body.replace(key,key+"""
  if not packet then
   local st=emu.getState()
   sync(st)
   if #queue>0 and queue[1][1]:byte(1)==10 then
    packet,tile=table.unpack(queue[1])
    reads=0;claimed=false
    record(st,'head',pb(0))
   end
  end""")
        with patch.object(Path,'read_text',status):
            return base.preclaim(ROOT/(name+part),arm/'front/row/literal/paced/merge/B03',
                                 board,int(mode[5:]))
    if mode.startswith('owned'):
        return base.preclaim(ROOT/(name+part),arm/'front/row/literal/paced/merge/B03',
                             board,int(mode[5:]),owned=True)
    old=base.old.prev.old
    class Producer(base.old.prev.Trace):
        def publish(self):
            if self.generation==67 and self.flight:
                print('descriptor',self.open['slot'],len(self.open['data']),self.flight[2],flush=True)
            return super().publish()
    with patch.object(base,'ROOT',ROOT),patch.object(base,'PREV',board.parent),patch.object(base,'GATE',board.name), \
         patch.object(base.old.prev,'Trace',Producer),patch.object(old,'CHECK',old.CHECK+(WATCH if part.endswith('trace') else '')):
        base.main(name,mode,part,arm=arm,table_gen=6)

if __name__=='__main__':main(*sys.argv[1:4])
