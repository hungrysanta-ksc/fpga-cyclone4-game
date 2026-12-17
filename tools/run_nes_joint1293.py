# SPDX-License-Identifier: MIT
"""1293. Run the linked ARM candidates against the unchanged stride receiver."""
import sys
from unittest.mock import patch
from run_nes_joint1291 import base, WATCH
from stage_nes_joint1292 import ROOT as PREV
from stage_nes_joint1293 import ROOT

WATCH=WATCH.replace('local src1290=0','''local src1290,len1292=0,0
emu.addMemoryCallback(function(a,v)
 if a==0x4305 then len1292=v else len1292=(len1292&255)+256*v end
end,emu.callbackType.write,0x4305,0x4306)''').replace(
 ",'source1290',src1290) end",",'source1290',src1290) src1290=(src1290+len1292)&65535 end")

def links(name):
    return ROOT/name,PREV/'stride'

def pinned(folder,src,board,lead):
    # Corrupt the second E8 while retaining a valid wire CRC. No op7
    # may be enqueued between observation and the revalidation rejection.
    import csv,json
    prev=base.old.prev
    test=prev.old.test
    class Fault(prev.Trace):
        previous=None
        changed=False
        def exchange(self,tx,t):
            rx=super().exchange(tx,t)
            if self.generation==67:
                if tx[0]==232 and rx[6]:
                    if self.previous is None:self.previous=rx[6:18]
                    else:
                        assert not self.changed and self.previous==rx[6:18]
                        b=bytearray(rx)
                        b[14]^=1
                        b[19]=test.crc(b[1:19],8)
                        self.changed=True
                        return bytes(b)
                if self.previous and tx[0]==225:assert tx[1] not in (7,3)
            return rx
    class Rejected(Exception):pass
    class Arm(prev.old.Clocked):
        def call(self,name,args):
            ok=super().call(name,args)
            if name=='nes_runtime165_step' and self.peer.generation==67 and not ok:
                assert self.peer.changed and not self.peer.rearmed
                state=bytes(self.uc.mem_read(self.symbols['nes_plan215'],30))
                assert state[7:10]==bytes([1,6,1]) and state[2:4]==bytes([67,0]),state.hex()
                raise Rejected(state.hex())
            return ok
    with patch.object(test,'BOARD',board),patch.object(test,'Timed',Arm),patch.object(test,'Bus',Fault),patch.object(prev.old.prev,'LUA',prev.old.prev.LUA+prev.old.CHECK):
        try:test.run(folder,src,'release',lead,67,driver=prev.old.profile77,version=1278)
        except Rejected as exc:status=str(exc)
        else:raise AssertionError('mutated descriptor passed')
    assert len((folder/'records.jsonl').read_text().splitlines())==66
    with (folder/'cpu.csv').open() as fp:
        events=[(k,a) for g,t,v,l,k,a in csv.reader(fp) if g=='67']
        assert sum(k=='consume' for k,a in events)==0
        assert not any(k=='ppu' or (k=='ack' and a.startswith('0103')) for k,a in events)
    (folder/'rejected.json').write_text(json.dumps(dict(arm_error=status,frame=971)))

def main(name,mode,part):
    arm,board=links(name)
    if mode.startswith('pin'):
        return pinned(ROOT/(name+part),arm/'front/row/literal/paced/merge/B03',board,int(mode[3:]))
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
