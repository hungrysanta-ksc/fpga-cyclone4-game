# SPDX-License-Identifier: MIT
"""A dense frame with no safe gap must abort before BEGIN; accept the next frame."""
from check_battle1466 import *
from check_nes_hybrid1275 import Receiver,REGS,crc,UC_ARM_REG_PC,UC_ARM_REG_LR,UC_ARM_REG_R0
from plan_cart1106 import blocks
def guard(mode):
    original=Receiver.transfer
    seen=[]
    def send(m,u,addr,size,userdata):
        _,tx,rx,n=(u.reg_read(r) for r in REGS)
        raw=bytes(u.mem_read(tx,n))
        if raw[0]!=211 or m.cursor!=1:return original(m,u,addr,size,userdata)
        assert raw[1:5]==bytes([0,0,1,0]) and crc(raw[:6],8)==raw[6]
        assert m.index==len(m.blocks)-1 and not m.prepared
        seen.append(1)
        u.mem_write(rx,m.status())
        m.prepared=True
        m.blocks[-1]=struct.pack('>HHQ',0xe002,1,6)
        u.reg_write(UC_ARM_REG_R0,1)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    a=c.Trial(OUT/'trial',mode,c.layout(OUT/'trial',mode))
    bad=[[1]*1386,[min(y//5,41)%32*8+y%8 for y in range(224)],[],[],[30<<36]*224,[15,39,25,41]*8,[],[]]
    good=[[1]*33,[y%8 for y in range(224)],*bad[2:]]
    with patch.object(Receiver,'transfer',send):
        a.restart([blocks(bad,generation=1)])
        a.uc.mem_write(a.symbols['nes_board_id'],bytes([191]))
        a.retired=True
        a.peer.generation=1
        for i in range(64):
            assert a.call('nes_runtime165_step',[a.runtime])
            if seen and a.index==len(a.blocks):break
        assert seen==[1] and not a.trace and a.cursor==1
        a.source.append(blocks(good,generation=2))
        assert a.play_frame(2)
        print('PASS dense abort and resume',mode)
if __name__=='__main__':
    for mode in ['debug','release']:guard(mode)
