# SPDX-License-Identifier: MIT
"""Retain the 1280 DMA probes and trace actual status responses and map arrivals."""
import sys,csv
from pathlib import Path
from unittest.mock import patch
from stage_nes_joint1281 import ROOT,BASE
from stage_nes_joint1280 import PREV
from run_nes_joint1280 import CHECK,test,Meter,Queue,profile77,prev

class Trace(Queue):
    def __init__(self,*args):
        self.events=[]
        super().__init__(*args)
    def exchange(self,tx,t):
        rx=super().exchange(tx,t)
        if tx[0] in (224,232,225,233):
            self.events.append((self.generation,round(t),tx[0],(rx if tx[0] in (224,232) else tx[1:17]).hex()))
        return rx
    def close(self):
        path=self.fp.name
        super().close()
        with open(path.replace('cpu.csv','responses.csv'),'w',newline='') as fp:csv.writer(fp).writerows(self.events)

class Monitor(Meter):
    def status(self):
        self.peer.events.append((self.peer.generation,round(self.now),208,round(self.ready)))
        return super().status()

class CycleCounter:
    def monitor(self,*args):
        from unicorn import UC_HOOK_MEM_READ
        # The modeled active cycle counter now charges the guard loops too.
        # Allow extra Thumb instructions at cold start, still bounded.
        if hasattr(self,"cycle_hook"):return super().monitor(*args)
        execute=self.uc.emu_start
        def run(*args,**kw):
            assert kw['count']==4000000
            kw['count']=12000000
            return execute(*args,**kw)
        self.uc.emu_start=run
        def read_cycles(uc,access,address,size,value,user):
            ticks=round(self.clock/test.RATIO)+3*self.insns
            uc.mem_write(address,(ticks&0xffffffff).to_bytes(4,'little'))
        self.cycle_hook=self.uc.hook_add(UC_HOOK_MEM_READ,read_cycles,begin=0xe0001004,end=0xe0001004)
        self.uc.mem_write(self.symbols['nes_cost471_available'],bytes([1,0,0,0]))
        super().monitor(*args)

class Clocked(CycleCounter,Monitor):pass
class ClockedGuard(CycleCounter,test.Timed):pass

def preclaim(folder,client,src):
    # Model a persistent STOP on the status port before the first read.
    # There is no packet owned by the CPU and therefore no packet ACK.
    class Quiescent(Exception):pass
    class Watch(test.Bus):
        def rpc(self,*args,**kw):
            super().rpc(*args,**kw)
            if self.generation!=6:return
            cut=next((i for i,x in enumerate(self.history) if x[3]=='stop'),None)
            if cut is None:return
            observed=self.history[cut:]
            assert self.history[cut-1][3:]==('head','10')
            assert all(x[3] in ('stop','map') for x in observed)
            if observed[-1][0]-observed[0][0]>=2*test.PERIOD:
                raise Quiescent
    read=Path.read_text
    def inject(file,*args,**kw):
        body=read(file,*args,**kw)
        if file.name!='nes_joint1276.lua':return body
        return body.replace('pb(0)==3 and pw(8)==@STOP@','pb(0)==10 and pw(8)==6').replace(
            "assert(packet and a-0x400000<#packet",
            "if packet and pb(0)==10 and pw(8)==6 then record(emu.getState(),'read',a) end; assert(packet and a-0x400000<#packet")
    with patch.object(Path,'read_text',inject),patch.object(test,'BOARD',client),patch.object(test,'Bus',Watch):
        try:test.run(folder,src,'release',24,6,driver=profile77,version=1278)
        except Quiescent:pass
        else:raise AssertionError('pre-admission STOP did not quiesce')
    assert len((folder/'records.jsonl').read_text().splitlines())==5

def main(trial,mode,part,src=None,client=None):
    arm,_,receiver=trial.partition('+')
    if src is None:src=PREV/'B03' if arm=='base' else ROOT/arm/'B03'
    if client is None:client=ROOT/receiver if receiver else BASE/'held02'
    if mode=='preclaim':return preclaim(ROOT/part,client,src)
    if mode in ('guard','fault','stop'):
        if mode=='stop':
            import stop_nes_joint1280 as stop
            with patch.object(stop,'PREV',src.parent):stop.main(ROOT/part,client,oam_gen=3)
            return
        if mode=='guard':from check_nes_joint1278 import main as check
        else:from fault_nes_joint1278 import main as check
        if mode=='fault':check(ROOT/part,client,src,after_admission=True)
        elif 'dwt' in part:
            import check_nes_joint1276 as safety
            with patch.object(safety,'Timed',ClockedGuard):check(ROOT/part,client,src)
        else:check(ROOT/part,client,src)
        return
    with patch.object(test,'BOARD',client),patch.object(test,'Timed',Clocked if 'dwt' in part else Monitor),patch.object(test,'Bus',Trace), \
         patch.object(prev,'LUA',prev.LUA+CHECK):
        for lead in (24,6):
            test.run(ROOT/f'{trial}-{mode}-{part}-{lead}',src,mode,lead,71,
                     title=part.startswith('title'),driver=profile77,version=1278)

if __name__=='__main__':main(*sys.argv[1:4])
