# SPDX-License-Identifier: MIT
"""Linked ARM RUN with injected ticks, mock empty D0 replies and explicit STOP."""
from check_nes_hybrid1275 import Receiver,crc,SPI,RECEIVER,REGS,UC_ARM_REG_PC,UC_ARM_REG_LR,W,V,L,R
from spi_fps1463 import OUT
import json

class Idle(Receiver):
    calls=0
    def transfer(self,u,*args):
        self.last=(u.mem_read(u.reg_read(REGS[1]),1)[0],u.reg_read(REGS[3]))
        assert self.last in ((0xd0,8),(0xe0,20)),self.last
        data=bytes([0xd6 if self.last[0]==0xd0 else 0xf7])+bytes(self.last[1]-3)
        u.mem_write(u.reg_read(REGS[2]),b'\x00'+data+bytes([crc(data,8)]))
        u.reg_write(REGS[0],1)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
        self.calls+=1

def probe(root,mode,board,limit):
    m=Idle(OUT/root/mode/'link/src/obj-nes-100/sd2snes.elf')
    m.uc.mem_write(m.symbols['nes_board_id'],bytes([board]))
    runtime,ctx,stub=0x20030000,0x20032000,W-16
    m.uc.mem_write(stub,b'\x40\x68\x70\x47\x00\x78\x70\x47')
    m.uc.mem_write(ctx,b'\x01'+bytes(7))
    import struct
    m.uc.mem_write(0x2003f000,struct.pack("<8I",SPI|1,stub|1,stub+5,ctx,limit,R,1,1))
    ok=m.call('nes_runtime165_begin',[runtime,RECEIVER,V,L])
    long_only=board==0x87 and root in ('long','control')
    assert bool(ok)==(mode=='release' or limit!=0 or long_only),(root,mode,board,limit,ok)
    steps=[]
    if ok:
        for tick in (0,5999,6000,6001,360000,720000):
            m.uc.mem_write(ctx+4,tick.to_bytes(4,'little'))
            n=m.calls
            ok=m.call('nes_runtime165_step',[runtime])
            if limit and tick>=limit:
                assert not ok and m.calls==n
                break
            assert ok and m.calls>n,(root,tick,ok,m.calls)
            steps.append(tick)
        else:
            n=m.calls
            m.uc.mem_write(ctx,b'\0')
            assert not m.call('nes_runtime165_step',[runtime]) and m.calls==n
        if long_only:
            assert int.from_bytes(m.uc.mem_read(m.symbols['last_wire1463'],4),'little')==((m.last[0]<<24)|0x800000|m.last[1])
    return dict(root=root,mode=mode,board=board,limit=limit,accepted_ticks=steps,calls=m.calls)

if __name__=='__main__':
    cases=[('trial','debug',135,6000),('trial','debug',135,0),('trial','release',135,0)]
    for key in ('long','control'):
        cases.extend([(key,'debug',135,0),(key,'debug',134,0),(key,'debug',134,6000)])
    rows=[probe(*case) for case in cases]
    (OUT/'clock.json').write_text(json.dumps(rows))
    print('PASS',len(rows),'deadline, long mode, STOP')
