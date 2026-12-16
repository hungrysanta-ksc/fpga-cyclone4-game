# SPDX-License-Identifier: MIT
"""Drive the complete linked runtime, including early callbacks, with a synthetic credit/receipt peer."""
from check_nes_hybrid1275 import Run, REGS, UC_ARM_REG_R0, UC_ARM_REG_PC, UC_ARM_REG_LR, Receiver, crc, D1, OLD, Machine, palette, R, words
from check_nes_transport584 import Output
from collections import defaultdict
from hashlib import sha256
from binascii import crc_hqx
from check_nes_hybrid1275 import W


class Peer(Output):
    def exchange(self,tx,t):
        if tx[0]==0xeb:
            assert len(tx)==7 and int.from_bytes(tx[1:3],'little')==self.generation
            assert tx[5]==crc(tx[:5],8) and tx[6]==165
            return bytes(7)
        if tx[0]==0xe9:
            self.advance(t)
            assert not self.jobs and not self.end and tx[-1]==165 and tx[-2]==crc(tx[:-2],8)
            data=tx[4:-4]
            assert len(data)==int.from_bytes(tx[1:3],'little')
            assert crc_hqx(data,65535)==int.from_bytes(tx[-4:-2],'big')
            for _ in range(tx[3]):
                code=data[0]
                assert code in (0,1,128,129,130,131)
                offset=1 if code&128 else 2
                assert int.from_bytes(data[offset:offset+2],'little')==self.generation
                if code==131:
                    assert len(data)==3
                    self.end=True
                else:
                    kind=int(code in (1,129))
                    size=16<<kind
                    slot=0 if code==130 else int.from_bytes(data[offset+2:offset+4],'little')
                    assert slot<(128 if kind else 1024)
                    self.jobs.append((kind,slot*size,size,self.token))
                    self.token+=1
                length=(3 if code>=130 else 7+kind) if code&128 else 16+2*data[1].bit_count()
                assert len(data)>=length
                data=data[length:]
            assert not data
            self.accepted+=1
            return bytes(len(tx))
        if tx[0]!=0xe1:return super().exchange(tx,t)
        self.advance(t)
        assert crc_hqx(tx[:-2],65535)==int.from_bytes(tx[-2:],'big')
        b=tx[1:-2]
        if b[0]==1:
            assert self.sent==self.retired
            self.start_seq=self.sent
            self.active_gen=int.from_bytes(b[8:10],'little')
        assert self.generation==self.active_gen==int.from_bytes(b[8:10],'little')
        assert int.from_bytes(b[2:4],'little')==self.sent-self.start_seq and self.sent-self.retired<4
        if b[0]==7:
            assert self.jobs and int.from_bytes(b[16:20],'little')==self.jobs[0][3]
            assert not any(p[1][0]==7 for p in self.pending)
            self.bulk+=1
        self.sent+=1
        self.max_used=max(self.max_used,self.sent-self.retired)
        due=max(t,self.pending[-1][0] if self.pending else t)+self.delay
        self.pending.append((due,b))
        return bytes(len(tx))

class Wire(Run):
    unmetered=False
    def start(self):
        self.peer=Peer(2)
        self.t=0
        self.total=0
        self.cut=None
        self.trace=[]
        self.calls=[]
        self.start_session(early=True)

    def transfer(self,uc,addr,size,userdata):
        _,txptr,rxptr,n=(uc.reg_read(reg) for reg in REGS)
        tx=bytes(uc.mem_read(txptr,n))
        op=tx[0]
        self.calls.append(op)
        self.t+=1
        if op in (0xd0,0xd1,0xd2,0xd3):
            return Receiver.transfer(self,uc,addr,size,userdata)
        if op!=0xe0 and op!=0xe8:
            self.trace.append(tx)
        rx=self.peer.exchange(tx,self.t)
        if self.cut=='stop' and op==0xe1 and tx[1]==3:
            uc.mem_write(W-8,b'\x00')
            self.cut='rejected'
        elif self.cut=='identity' and op==0xe0 and rx[7:9]==b'\x01\x03' and self.peer.active_gen==int.from_bytes(rx[15:17],'little'):
            # Flip only generation; recompute CRC so the identity check is exercised.
            data=bytearray(rx)
            data[15]^=1
            data[19]=crc(data[1:19],8)
            rx=bytes(data)
            self.cut='rejected'
        if rxptr:uc.mem_write(rxptr,rx)
        uc.reg_write(UC_ARM_REG_R0,1)
        uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))

    def play(self,g,packets):
        self.index=0
        self.blocks=packets
        self.gen=g+904
        self.prepared=False
        self.retired=True
        self.fast=False
        self.peer.generation=g
        self.peer.rearmed=False
        for i in range(len(packets)+8):
            ok=self.call('nes_runtime165_step',[self.runtime])
            self.total+=self.insns
            if not ok and self.cut=='rejected':
                assert not self.peer.rearmed and self.fast
                rr=self.layout['nes_resident211']
                assert words(self,R+rr['fault'],1)
                assert not words(self,R+rr['resident'],288)
                assert words(self,R+rr['map_stale'],16)==(1<<128)-1
                return None
            assert ok,(g,i,self.index,self.t,self.peer.calls[-1:],len(self.trace),[b[:6].hex() for b in self.trace[-4:]])
            if self.peer.rearmed:
                assert self.index==len(packets) and self.peer.active_gen==g
                return self.fast
        raise AssertionError((g,self.index))

def compare_links(root,mode,packets=None,map_poll_cut=False):
    layout=Machine(OLD/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    baseline,current=[Wire(x,mode,layout) for x in (OLD,root)]
    baseline.start()
    current.start()
    if packets is None:
        stream=defaultdict(list)
        for line in D1.read_text().splitlines():
            f,i,d=line.split()
            stream[int(f)].append(bytes.fromhex(d))
        packets=list(stream.values())
    hit=[]
    for g,blocks in enumerate(packets,1):
        before=len(current.trace)
        first,second=baseline.t,current.t
        baseline.play(g,blocks)
        if current.play(g,blocks):hit.append(g)
        assert baseline.trace[before:]==current.trace[before:],g
        # 1277 F may retire a fragmented map with one E0 instead of 96.
        old,new=baseline.calls[first:],current.calls[second:]
        assert [x for x in old if x!=0xe0]==[x for x in new if x!=0xe0],g
        saved=old.count(0xe0)-new.count(0xe0)
        assert saved in ((0,95) if map_poll_cut else (0,)),(g,saved)

    summary=dict(frames=g,fast=hit,e1=current.peer.sent,retired=current.peer.retired,
                 e9=sum(p[0]==0xe9 for p in current.trace),ea=sum(p[0]==0xea for p in current.trace),
                 max_pending=current.peer.max_used,payload_sha256=sha256(b''.join(current.trace)).hexdigest())
    summary['base_steps_estimate']=baseline.total
    summary['candidate_steps_estimate']=current.total
    assert summary['ea']==g and summary['e1']==summary['retired']
    if len(packets)==71:
        for fault in ('stop','identity'):
            current.start()
            for i in range(1,hit[0]):current.play(i,packets[i-1])
            current.cut=fault
            assert current.play(hit[0],packets[hit[0]-1]) is None
            current.start()
            for i in (1,2):assert not current.play(i,packets[i-1])
            assert current.trace==baseline.trace[:len(current.trace)]
            # Verify both target maps from actual expansion lengths and offsets.
            cover=[bytearray(4096),bytearray(4096)]
            for p in current.trace:
                if p[0]!=0xe1 or p[2]!=2:continue
                assert p[1] in (2,4)
                page=cover[int.from_bytes(p[9:11],'little')-1]
                at=int.from_bytes(p[11:13],'little')
                length=int.from_bytes(p[13:15] if p[1]==2 else p[15:17],'little')
                assert at+length<=4096 and not any(page[at:at+length])
                page[at:at+length]=bytes([1])*length
            assert all(all(page) for page in cover)
            summary[fault+'_restart_packets']=len(current.trace)
    return summary
