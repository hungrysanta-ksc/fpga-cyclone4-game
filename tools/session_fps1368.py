# SPDX-License-Identifier: MIT
"""Replay a KURO7 pin capture with a credit peer. Synthetic ticks test boundaries only."""
from check_fps1368 import *
from wire_galaga1304 import Trial,blocks,Machine,palette
from run_nes_input_arm1192 import REGS,RETURN,UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_XPSR,UC_ARM_REG_PC
from unicorn import UC_HOOK_CODE
from report_fps1368 import decode,summary

class Replay(Trial):
    def start_session(self,early=False):
        self.uc.mem_write(self.symbols['nes_board_id'],b'\xa0')
        super().start_session(early)

def compare(arm,layout,stream,baseline=BASE,distinct=False):
    reference=None
    hashes=[]
    for mode in ('debug','release'):
        for root in (baseline,arm):
            t=Replay(root,mode,layout)
            t.restart(stream)
            for i in range(1,5):
                assert t.play_frame(i)
            current=(t.calls.copy(),t.trace.copy())
            if distinct:
                hashes.append(sha(b''.join(current[1])))
                if mode=='release':assert hashes[-1]==hashes[-3]
                reference=current
            else:
                if reference is None:reference=current
                assert current==reference
            for fault in ('identity','stop'):
                t.restart(stream)
                for i in (1,2):assert t.play_frame(i)
                cold=t.trace.copy()
                t.cut=fault
                assert not t.play_frame(3)
                t.restart(stream)
                for i in (1,2):assert t.play_frame(i)
                assert t.trace==cold
    if distinct:
        return dict(steps=4,before=hashes[0],after=hashes[1],matched_mode_pairs=2,identity_rejected=True,stop_cold_replay=True)
    return dict(steps=4,calls=len(reference[0]),output_sha256=sha(b''.join(reference[1])),
                matching_links=4,identity_rejected=True,stop_cold_replay=True)

class Session(Trial):
    def start_session(self,early=False):
        self.uc.mem_write(self.symbols['nes_board_id'],b'\xa0')
        self.runtime=self.symbols['native_runtime165']
        self.retired=True
        self.peer.generation=1
        self.peer.rearmed=False
        self.token=0
        self.now=0xfffff000
        self.limits=[]
        self.initial=0
        self.stamps=[]
        self.loops=0
        for name in ('native_transfer165','native_service165','ff3_play_step','nes_runtime165_begin','guard'):
            a=self.symbols[name]&~1
            self.uc.hook_add(UC_HOOK_CODE,self.mock,name,a,a)
        self.tick(0)
    def tick(self,t):
        self.uc.mem_write(self.symbols['ticks'],struct.pack('<I',(self.now+t)&0xffffffff))
    def mock(self,u,pc,size,name):
        if name=='native_transfer165':
            if self.mid_poll and len(self.stamps)==5:
                assert u.mem_read(u.reg_read(REGS[1]),1)[0]==0xd0
                self.tick(6000)
            return self.transfer(u,pc,size,None)
        if name=='nes_runtime165_begin':
            u.mem_write(self.symbols['nes_cost471_available'],struct.pack('<I',1))
            self.limits.append(int.from_bytes(u.mem_read(u.reg_read(UC_ARM_REG_SP)+16,4),'little'))
            return
        value=1
        if name=='guard':
            self.initial+=10000
            u.mem_write(0xe0001004,struct.pack('<I',self.initial&0xffffffff))
            return
        if name=='ff3_play_step':
            self.loops+=1
            assert self.loops<800
            if self.peer.rearmed:
                self.stamps.append(self.t)
                if self.test_windows and len(self.stamps)==3:self.initial+=42000000
                self.peer.generation+=1
                self.peer.rearmed=False
                assert self.peer.sent==self.peer.retired
            self.tick((self.times+[5999 if self.mid_poll else 6000])[len(self.stamps)])
        u.reg_write(REGS[0],value)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))

def exercise(root,edition=1368,baseline=BASE,mid_poll=False):
    layout=Machine(root/'debug/link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    parts=fields('kuro',OUT=core,edition=1348)
    stream=[blocks(parts,generation=i) for i in range(1,6)]
    t=Session(root,'debug',layout)
    t.test_windows=edition in (1370,1371,1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1411,1412)
    t.times=[99,2000,2499,4799,5999] if t.test_windows else [99,100,2999,3000,5999]
    t.mid_poll=mid_poll
    t.restart(stream)
    u=t.uc
    u.reg_write(REGS[0],0x23602799)
    u.reg_write(REGS[1],0x23602799)
    u.reg_write(UC_ARM_REG_SP,t.symbols['__stack']-512)
    u.reg_write(UC_ARM_REG_LR,RETURN|1)
    u.reg_write(UC_ARM_REG_XPSR,1<<24)
    entry=next(v for k,v in t.symbols.items() if k.startswith('native_frames222'))
    try:u.emu_start(entry|1,RETURN+2,count=40000000)
    except Exception:
        print('pc',hex(u.reg_read(UC_ARM_REG_PC)),t.loops,t.limits,t.calls[-15:],t.index,t.stamps)
        raise
    assert u.reg_read(UC_ARM_REG_PC)==RETURN,(hex(u.reg_read(UC_ARM_REG_PC)),t.loops,t.initial,t.stamps)
    assert t.limits==[6000] and len(t.stamps)==5
    if mid_poll:
        assert t.calls[-1]==0xd0 and t.t>t.stamps[-1]
    else:
        assert t.stamps[-1]==t.t
    buf=u.mem_read(t.symbols['ptrcache'],7616)
    h=struct.unpack_from('<8I',buf)
    assert h[:6]==(0x3531425a,edition,5,5999,1,0),h
    assert h[7]==5 and t.calls.count(0xea)==5
    assert struct.unpack('<II',u.mem_read(t.symbols['nes_budget210']+1108,8))==(2,2)
    assert sum(struct.unpack_from('<I',buf,464+i*92)[0] for i in range(12))==5
    from decode_cart1155 import ack_cycles
    gaps=ack_cycles(buf,5,edition)
    assert min(gaps)>0 and abs(max(gaps)-max(struct.unpack_from('<I',buf,7040+32*i)[0] for i in range(12)))<=(2047 if edition in (1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1411,1412) else 0)
    # Match started,limit and the fixed suffix of nes_native_runtime165.h
    assert buf.count(struct.pack('<II',t.now,6000),1568,3008)==1
    base=buf.index(struct.pack('<II',t.now,6000),1568,3008)
    assert struct.unpack_from('<HBBB',buf,base+24)==(5,1,21 if mid_poll else 0,0),struct.unpack_from('<HBBB',buf,base+24)
    assert h[6]==int(mid_poll)
    print('PASS',t.limits,h,gaps,t.stamps)
    detail=decode(buf,board=0xa0)
    if t.test_windows:assert (detail['over500'],detail['ack47'],detail['ack20'])==(1,1,2),detail
    assert summary(detail)['intervals']==4 and detail['runtime']['result']==1
    assert struct.unpack_from('<I',buf,1568+1392)[0]==6000
    if mid_poll and edition==1368:return
    (root/'synthetic.bin').write_bytes(buf)
    (root/'timer.json').write_text(json.dumps(dict(limit=t.limits[0],elapsed=t.times,w1=2,w2=2,
        deadline=6000,frames=5,ea=5,counter_wrap=True,receiver=detail["runtime"]["receiver_error"],replay=compare(root,layout,stream,baseline,edition in (1371,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1411,1412)),
        model='Injected ticks, SPI peer and pad. Not real timing.')))

if __name__=='__main__':exercise(OUT/sys.argv[1])
