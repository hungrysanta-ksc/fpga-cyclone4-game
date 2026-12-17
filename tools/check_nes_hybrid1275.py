# SPDX-License-Identifier: MIT
"""Compare 1160 and hybrid ARM planners with the same checked input and simulated receipts."""
from run_nes_input_arm1192 import Receiver, crc, SPI, RECEIVER, REGS, D1, UC_ARM_REG_R0, UC_ARM_REG_PC, UC_ARM_REG_LR
from stage_nes_hybrid1275 import OLD
from replay_nes_hybrid1275 import SAMPLES
from plan_cart1106 import fields,blocks,Machine,palette
from unicorn import UC_HOOK_CODE
from collections import defaultdict
from pathlib import Path
import sys,json,struct

R,V,L,W=0x20024000,0x20028000,0x2002d000,SPI-16
def words(m,p,n):
    return int.from_bytes(m.uc.mem_read(p,n),'little')
class Run(Receiver):
    def __init__(self,root,mode,layout):
        src=root/mode/'link/src'
        self.layout=layout
        super().__init__(src/'obj-nes-100/sd2snes.elf')
        self.uc.mem_write(self.symbols['nes_board_id'],b'\x95')
        self.uc.mem_write(L,palette())
        self.uc.mem_write(W,b'\x70\x47')
        self.uc.hook_add(UC_HOOK_CODE,self.writer,begin=W,end=W)
        if 'nes_project1275' in self.symbols:
            addr=self.symbols['nes_project1275']&~1
            self.uc.hook_add(UC_HOOK_CODE,self.enter,begin=addr,end=addr)
        self.probe=None
        self.init()

    def init(self):
        self.call('nes_native165_reset',[RECEIVER])
        self.call('nes_resident211_reset',[R])
        self.uc.mem_write(V,bytes(self.layout['nes_native_video165']['size']))
        self.token=0

    def transfer(self,uc,addr,size,userdata):
        if uc.mem_read(uc.reg_read(REGS[1]),1)[0]!=0xe0:
            return super().transfer(uc,addr,size,userdata)
        assert uc.reg_read(REGS[3])==20
        body=b'\xf7'+bytes(17)
        uc.mem_write(uc.reg_read(REGS[2]),b'\0'+body+bytes([crc(body,8)]))
        uc.reg_write(UC_ARM_REG_R0,1)
        uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))

    def start_session(self,early=False):
        # Actual runtime reset, with a service callback forced low on STOP.
        self.runtime=0x20030000
        stub=W-16
        self.uc.mem_write(stub,b'\x00\x20\x70\x47\x00\x78\x70\x47\x01')
        assert self.call('nes_runtime165_begin',
            [self.runtime,RECEIVER,V,L,SPI|1,stub|1,stub+5,stub+8,10000,R,1,1])
        self.token=0
        # Planner test uses synchronous descriptor collection, no early map callback.
        if not early:self.uc.mem_write(R+self.layout['nes_resident211']['offer_map'],bytes(4))

    def enter(self,uc,pc,size,user):
        if self.probe is None:
            addr=uc.reg_read(UC_ARM_REG_LR)&~1
            self.probe=uc.hook_add(UC_HOOK_CODE,self.leave,begin=addr,end=addr)

    def leave(self,uc,pc,size,user):
        self.fast=bool(uc.reg_read(UC_ARM_REG_R0))

    def writer(self,uc,pc,size,user):
        assert uc.reg_read(REGS[1])==self.bank
        self.plans.append(bytes(uc.mem_read(uc.reg_read(REGS[2]),self.layout['nes_plan191']['size'])))
        uc.reg_write(UC_ARM_REG_R0,1)
        uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))

    def call(self,name,args):
        if len(args)>4:
            self.uc.mem_write(0x2003f000,struct.pack('<%dI'%(len(args)-4),*args[4:]))
        return super().call(name,args)

    def eligibility(self):
        # Only perturb the preflight inputs; restore them before actual planning.
        src=self.layout['nes_native165']
        rr=self.layout['nes_resident211']
        samples=[
            (R+rr['active'],bytes([self.bank])),
            (R+rr['displayed'],b'\0'),
            (R+rr['serial'],struct.pack('<I',2)),
            (RECEIVER+src['counts']+6,b'\x01\x00'),
            (RECEIVER+src['counts']+10,b'\x40\x00'),
            (RECEIVER+src['patch_count'],b'\x03'),
            (RECEIVER+src['dirty_chr'],b'\x01\x00')]
        for addr,data in samples:
            prev=bytes(self.uc.mem_read(addr,len(data)))
            self.uc.mem_write(addr,data)
            before=bytes(self.uc.mem_read(R,rr['size']))
            assert not self.call('nes_project1275',[RECEIVER,V,R])
            assert before==bytes(self.uc.mem_read(R,rr['size']))
            self.uc.mem_write(addr,prev)
        return len(samples)

    def frame(self,g,packets,abort=False):
        self.index=0
        self.blocks=packets
        self.gen=g+904
        self.prepared=self.retired=False
        for i in range(len(packets)-1):
            assert self.poll()==1 and self.index==i+1,(g,i,self.events)
        self.retired=True
        assert self.call('nes_native165_prepare',[RECEIVER,1,SPI|1,0])
        assert self.poll()==1 and self.index==len(packets)
        self.plans=[]
        self.fast=False
        rr=self.layout['nes_resident211']
        vv=self.layout['nes_native_video165']
        assert self.call('nes_resident211_begin',[R,1,1,g,W|1,0])
        self.bank=words(self,R+rr['target'],1)
        assert self.call('nes_native_video211_plan',[RECEIVER,L,V,R]),(g,words(self,V+vv['error'],1))
        count=self.insns
        if abort=='coverage' and self.fast:self.cases=self.eligibility()
        def vid(field,n):return bytes(self.uc.mem_read(V+vv[field],n))
        raw=vid('patch',2298) if vid('patch_count',1)[0] else b''
        # Exclude expired scratch, function pointers and next-BEGIN hash chains.
        data=(vid('map',4096),vid('oam',544),vid('cgram',512),vid('hdma',int.from_bytes(vid('hdma_size',2),'little')),
              vid('hofs',896),vid('display_mask',1),vid('map_dirty',11),vid('bg_count',14),raw,b''.join(self.plans),
              bytes(self.uc.mem_read(R,rr['first_bg_rows'])),bytes(self.uc.mem_read(R+rr['map_stale'],rr['write']-rr['map_stale'])))
        mask=words(self,R+rr['map_upload'],8)
        serial=words(self,R+rr['serial'],4)
        if abort:
            if abort=='coverage':
                # Deliberately keep sink IDLE after identity/coverage checks.
                # The intact control reaches the state check with no fault.
                sink=0x20034000
                self.uc.mem_write(sink,bytes(1024))
                self.uc.mem_write(sink+16,struct.pack('<IH',serial,g))
                self.uc.mem_write(sink+30,b'\x00\x00\x01')
                assert not self.call('nes_sink212_seal',[sink,V,R])
                assert words(self,sink+31,1)==0
                bits=words(self,R+rr['used'],128) & ~words(self,R+rr['dirty'],128) & ~1
                assert bits
                addr=R+rr['resident']+144*self.bank
                self.uc.mem_write(addr,(words(self,addr,128)^(bits&-bits)).to_bytes(128,'little'))
                assert not self.call('nes_sink212_seal',[sink,V,R])
                assert words(self,sink+31,1)==5
                self.call('nes_resident211_abort',[R])
            elif abort=='stop':
                self.uc.mem_write(W-8,b'\x00')
                assert not self.call('nes_runtime165_step',[self.runtime])
            else:
                assert not self.call('nes_resident211_commit',[R,serial,g,self.bank,0])
            assert words(self,R+rr['fault'],1) and not words(self,R+rr['open'],1)
            assert not self.call('nes_resident211_commit',[R,serial,g,self.bank,1])
            assert not any(self.uc.mem_read(R+rr['resident'],288))
            assert bytes(self.uc.mem_read(R+rr['map_stale'],16))==b'\xff'*16
        else:
            assert self.call('nes_resident211_commit',[R,serial,g,self.bank,1])
            self.call('nes_native165_consumed',[RECEIVER])
        return data,dict(fast=self.fast,insns=count,plans=len(self.plans),rows=mask.bit_count())

def run(root,mode,game=None):
    layout=Machine(OLD/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    a,b=[Run(p,mode,layout) for p in (OLD,root)]
    def compare(g,packets,abort=False):
        x,u=a.frame(g,packets,abort)
        y,v=b.frame(g,packets,abort)
        assert x==y,(g,[i for i,t in enumerate(x) if t!=y[i]],u,v)
        return dict(g=g,base=u['insns'],**v)
    stream=defaultdict(list)
    for line in D1.read_text().splitlines():
        f,i,data=line.split()
        stream[int(f)].append(bytes.fromhex(data))
    results=[]
    for g,(f,packets) in enumerate(stream.items(),1):
        results.append(dict(frame=f,**compare(g,packets)))
    assert len(results)==71
    print(mode,'stage',len(results),sum(r['fast'] for r in results),sum(r['base'] for r in results),sum(r['insns'] for r in results),flush=True)
    assert [r['frame'] for r in results]==list(range(905,976))
    assert any(r['fast'] for r in results)
    guards={}
    for fault in ('crc','token'):
        bad=Run(root,mode,layout)
        bad.blocks=stream[905]
        bad.prepared=bad.retired=False
        bad.spoil=fault
        assert not bad.poll()
        guards[fault]=[e['op'] for e in bad.events]
    for fault in ('stop','ack','coverage','missing_target'):
        a.start_session();b.start_session()
        for i in range(1,72):
            if results[i-1]['fast']:break
            compare(i,stream[i+904])
        if fault=='missing_target':
            for m in (a,b):
                rr=layout['nes_resident211']
                target=1-words(m,R+rr['active'],1)
                m.uc.mem_write(R+rr['resident']+144*target,bytes(144))
            guard=compare(i,stream[i+904])
            assert not guard['fast']
        else:
            guard=compare(i,stream[i+904],fault)
            assert guard['fast']
            a.start_session();b.start_session()
            cold=[compare(j,stream[j+904]) for j in (1,2)]
            assert all(not t['fast'] and t['rows']==64 for t in cold)
            guard['cold_rows']=[t['rows'] for t in cold]
        guards[fault]=guard
    guards['ineligible']=b.cases
    title=[]
    if game:
        a.init();b.init()
        for n in SAMPLES:
            parts=fields('smb3',OUT=game/str(n),edition=1275)
            for _ in range(3):
                g=len(title)+1
                title.append(dict(sample=n,**compare(g,blocks(parts,generation=g))))
        # Force a negative ACK after a warm plan. Cold replay must replace both pages.
        compare(g+1,blocks(parts,generation=g+1),True)
        a.init();b.init()
        restored=[compare(j,blocks(parts,generation=j)) for j in range(1,4)]
        assert all(not t['fast'] and t['rows']==64 for t in restored[:2])
        print(mode,'snapshots',sum(r['fast'] for r in title),restored,flush=True)
    return dict(stage=results,guards=guards,transitions=title,recovery=restored if game else [])
if __name__=='__main__':
    root=Path(sys.argv[1])
    report=run(root,sys.argv[2],Path(sys.argv[3]) if len(sys.argv)>3 else None)
    (root/(sys.argv[2]+'-check'+str(bool(report['transitions']))+'.json')).write_text(json.dumps(report,indent=2))
