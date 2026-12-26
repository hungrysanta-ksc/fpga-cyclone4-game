# SPDX-License-Identifier: MIT
"""Use the same three capture generations on both links. Driver is a register model."""
from prepare_fps1374 import OUT,BASE,OLD
from run_nes_joint1277 import Observe,v
from unicorn import UC_HOOK_MEM_READ
from pace_fps1373 import Wire,REGS,layout,Counter,make,cases,paced,cpu
import json,sys

def driver(root,mode,op,n,board=160,live=True):
    c=Observe(root/mode/'link/src/obj-nes-100/sd2snes.elf')
    c.n=n
    c.uc.mem_write(c.symbols['nes_board_id'],bytes([board]))
    v.write(c,c.symbols['nes_cost471_available'],1)
    if live:
        c.uc.hook_add(UC_HOOK_MEM_READ,lambda u,k,a,s,value,user:v.write(c,a,3*c.insns-950),
                      begin=0xe0001004,end=0xe0001007)
    assert c.call('nes_cf86_check094',[])
    c.uc.mem_write(0x2001a000,bytes([op])+bytes(n-1))
    assert c.call('native_transfer165',[0,0x2001a000,0x2001b000,n])
    assert [k for k,t in c.stamps]==[16,1<<20,3,16]
    a,b,d,e=[t for k,t in c.stamps]
    assert min(b-a,d-b,e-d,3*c.insns-e)>=168
    assert v.word(c,0x40020400)==0x440 and not v.word(c,0x40013004) and not v.word(c,0x40013000)
    assert c.hz==(5250000 if board!=0x94 else 2625000)
    return c.insns*3

class Bus(Wire):
    def transfer(self,u,addr,size,user):
        tx=u.mem_read(u.reg_read(REGS[1]),3)
        op,kind=tx[:2]
        self.us+=self.change
        if op==233:
            self.e9.append(self.us)
        if op==225 and kind==7:self.tile.append(self.us)
        super().transfer(u,addr,size,user)

def schedule(fw,stream,change):
    t=Bus(fw,'debug',layout(fw,'debug'))
    t.change=change
    t.e1=[];t.us=0;t.lag=2;t.after=-1;t.count=Counter();t.first={}
    t.restart(stream)
    for i in (1,2,3):
        pos=len(t.e1)
        t.e9=[];t.tile=[]
        assert t.play_frame(i) and t.peer.active_gen==i and t.peer.sent==t.peer.retired
    packet=t.e1[pos:]
    assert packet[0][2]==1 and packet[-1][2]==3
    origin=packet[0][1]
    return [(j,round((at-origin)*21.47727),kind) for j,at,kind in packet],dict(
        e9=len(t.e9),tile_packets=len(t.tile),first_e9_us=round(t.e9[0]-origin,2),
        last_e9_us=round(t.e9[-1]-origin,2),last_tile_us=round(t.tile[-1]-origin,2),
        begin_to_seal_us=round(packet[-1][1]-origin,2))

def main(root):
    assert (cpu.RTL/cpu.TREE/'sink-program.hex').read_bytes()==(OLD/'fit01/fit/inputs/sink-program.hex').read_bytes()
    profile={}
    for label,fw in [('before',BASE),('after',root)]:
        profile[label]={}
        for mode in ('debug','release'):
            costs=profile[label][mode]={}
            for op,n in [(208,8),(209,259),(224,20),(225,211),(232,20),(233,92)]:
                costs[f'{op:02X}']=driver(fw,mode,op,n)
            costs['slow']=driver(fw,mode,208,8,0x94)
            if label=='after':costs['stopped_counter']=driver(fw,mode,208,8,live=False)
    for mode in ('debug','release'):
        diff={profile['after'][mode][k]-val for k,val in profile['before'][mode].items() if k!='slow'}
        assert len(diff)==1 and max(diff)<0
    change=(profile['after']['debug']['D0']-profile['before']['debug']['D0'])/84
    print('driver',profile,flush=True)
    (root/'driver.json').write_text(json.dumps(profile,indent=2))
    report={}
    for label,(keys,masks) in cases.items():
        seq=make(keys,masks)
        for name,fw in [('before',BASE),('after',root)]:
            plan,cost=schedule(fw,seq,0 if fw==BASE else change)
            print(label,name,cost,flush=True)
            for dt in (0,4000,8000,12000):
                case=label+str(dt)
                row=report.setdefault(case,{})[name]=paced(fw,root/'paced'/case/name,seq,dt,plan)
                row['bus']=cost
                print(case,name,row['dma_starts'],row['seal_to_ack_ms'],row['ack_interval_ms'],flush=True)
        (root/'paced.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main(OUT/sys.argv[1])
