# SPDX-License-Identifier: MIT
"""Reuse the 1285 receiver, controls and timing probes with new ARM links."""
import sys
from unittest.mock import patch
import run_nes_joint1285 as old
from stage_nes_joint1287 import ROOT
from stage_nes_joint1286 import PREV
from receiver_nes_joint1285 import GATE


from run_nes_joint1286 import duplicate

def mismatch(folder,src,board):
    # The two early BG runs are now a single E9. Replay the first consumed
    # token on the next, different descriptor with a valid wire CRC.
    import csv,json
    prev=old.prev
    test=prev.old.test
    class Fault(prev.Trace):
        previous=None
        changed=False
        def exchange(self,tx,t):
            rx=super().exchange(tx,t)
            if self.generation==43:
                if tx[0]==232 and rx[6]:
                    if self.previous is None:self.previous=rx[6:18]
                    elif rx[6:18]!=self.previous:
                        assert not self.changed and self.previous[:8]!=rx[6:14]
                        assert self.previous[6:8]==rx[12:14]==bytes([43,0])
                        assert self.previous[8:]!=rx[14:18]
                        b=bytearray(rx)
                        b[14:18]=self.previous[8:]
                        b[19]=test.crc(b[1:19],8)
                        self.changed=True
                        return bytes(b)
                if self.changed and tx[0]==225:assert tx[1] not in (7,3)
            return rx
    class Rejected(Exception):pass
    class Arm(prev.old.Clocked):
        def call(self,name,args):
            ok=super().call(name,args)
            if name=='nes_runtime165_step' and self.peer.generation==43 and not ok:
                assert self.peer.changed and not self.peer.rearmed
                state=bytes(self.uc.mem_read(self.symbols['nes_plan215'],30))
                assert state[7:10]==bytes([2,6,1]) and state[2:4]==bytes([43,0]),state.hex()
                raise Rejected(state.hex())
            return ok
    with patch.object(test,'BOARD',board),patch.object(test,'Timed',Arm),patch.object(test,'Bus',Fault),patch.object(prev.old.prev,'LUA',prev.old.prev.LUA+prev.old.CHECK):
        try:test.run(folder,src,'release',24,43,driver=prev.old.profile77,version=1278)
        except Rejected as exc:status=str(exc)
        else:raise AssertionError('mutated descriptor passed')
    assert len((folder/'records.jsonl').read_text().splitlines())==42
    with (folder/'cpu.csv').open() as fp:
        events=[(k,a) for g,t,v,l,k,a in csv.reader(fp) if g=='43']
        assert sum(k=='consume' for k,a in events)==1
        assert not any(k=='ppu' or (k=='ack' and a.startswith('0103')) for k,a in events)
    (folder/'rejected.json').write_text(json.dumps(dict(arm_error=status,frame=947)))

def preclaim(folder,src,board,g,*,owned=False):
    from pathlib import Path
    test=old.prev.old.test
    read=Path.read_text
    def inject(file,*args,**kw):
        body=read(file,*args,**kw)
        if file.name!='nes_joint1276.lua':return body
        hit=f'pb(0)==10 and pw(8)=={g}'
        return body.replace('pb(0)==3 and pw(8)==@STOP@',hit).replace(
            "assert(packet and a-0x400000<#packet",
            f"if packet and {hit} then record(emu.getState(),'read',a) end; assert(packet and a-0x400000<#packet")
    class Idle(Exception):pass
    class Watch(test.Bus):
        def rpc(self,*args,**kw):
            super().rpc(*args,**kw)
            if self.generation!=g:return
            cut=next((i for i,x in enumerate(self.history) if x[3]=='stop'),None)
            if cut is None:return
            assert self.history[cut-1][3:]==('head','10')
            assert all(x[3] in ('stop','map') for x in self.history[cut:])
            if self.history[-1][0]-self.history[cut][0]>=2*test.PERIOD:raise Idle
    with patch.object(Path,'read_text',inject),patch.object(test,'BOARD',board), \
         patch.object(test,'Bus',test.Bus if owned else Watch),patch.object(test,'Timed',old.prev.old.ClockedGuard):
        try:test.run(folder,src,'release',24,g,driver=old.prev.old.profile77,version=1278)
        except Idle:assert not owned
        except AssertionError as ex:
            if not owned:raise
            info=ex.args[0]
            assert len(info)==4 and info[0]==g and info[2].startswith('e40a'),info
        else:raise AssertionError('missing column STOP')
    assert len((folder/'records.jsonl').read_text().splitlines())==g-1

def main(trial,mode,part,*,arm=None, table_gen=9):
    src=(arm or ROOT/trial)/'front/row/literal/paced/merge/B03'
    board=PREV/GATE
    old.prev.old.CHECK=old.prev.old.CHECK.replace('pb(0)==9 or','pb(0)==2 or pb(0)==9 or')
    folder=ROOT/(trial+part)
    if mode=='duplicate':return duplicate(folder,src,board)
    if mode=='mismatch':return mismatch(folder,src,board)
    if mode=='queued':return old.pending_stop(folder,board,src)
    if mode.startswith('head'):return preclaim(folder,src,board,int(mode[4:]))
    if mode=='idle6':
        test=old.prev.old.test
        run=test.run
        def second(path,link,m,lead,*args,**kw):
            assert lead==24
            return run(path,link,m,6,*args,**kw)
        with patch.object(test,'run',second),patch.object(test,'Timed',old.prev.old.ClockedGuard):
            return old.prev.old.preclaim(folder,board,src)
    if mode=='idle':
        with patch.object(old.prev.old.test,'Timed',old.prev.old.ClockedGuard):
            return old.prev.old.preclaim(folder,board,src)
    if mode=='held':
        import stop_nes_joint1280 as stop
        with patch.object(stop,'PREV',src.parent),patch.object(stop,'CHECK',old.prev.old.CHECK), \
             patch.object(stop.test,'Timed',old.prev.old.ClockedGuard):
            return stop.main(folder,board,oam_gen=20,extra=((2,table_gen),),fill_gen=15)
    if mode in ('release','debug','guard','fault'):
        if mode in ('guard','fault'):part=trial+part
        with patch.object(old.prev.old,'ROOT',ROOT),patch.object(old.prev.old,'Trace',old.prev.Trace):
            return old.prev.old.main(trial,mode,part,src,board)
    raise ValueError(mode)

if __name__=='__main__':main(*sys.argv[1:4])
