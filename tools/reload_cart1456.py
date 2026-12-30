# SPDX-License-Identifier: MIT
"""Exercise bank 1b via linked FatFS, checkpoint protocol and actual startup decisions."""
from hashlib import sha256
from struct import pack
from zlib import crc32
import json
from check_ff3_menu_arm import Player,fat16
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC,UC_ARM_REG_LR,UC_ARM_REG_R0
from prepare_cart1456 import OUT,ARM,BASE,MODES
from play_cart1413 import rom
from pathlib import Path

SLOT=(Path.home()/'Downloads/e2091500-80000-1b-Digital De.nsv').read_bytes()
GAME=rom('dds')
BODY=SLOT[36:]
assert crc32(GAME.read_bytes())==0xe2091500 and len(BODY)==17168


class Boot(Player):
    def __init__(self,path,disk,lag=0):
        super().__init__(path/'link/src',disk,0xe2091500)
        self.state=bytearray(len(BODY))
        self.ops=[]
        self.resumes=[]
        self.stage=0
        self.lag=lag
        self.flags=3
        self.stages=[]
        self.stop=False
        self.u.mem_write(self.sym['nes_board_id'],b'\x9f')
        self.u.mem_write(self.sym['nes_cart_battery'],b'\0')
        self.u.mem_write(self.sym['nes_cart_bytes'],pack('<I',0x80000))
        self.u.mem_write(self.sym['nes_prg_bytes'],pack('<I',0x40000))
        self.u.mem_write(self.sym['selected_rom'],GAME.name.encode()+b'\0')
        def stub(name,f):
            def invoke(u,*_):
                u.reg_write(UC_ARM_REG_R0,int(f()))
                u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
            a=self.sym[name]&~1
            self.u.hook_add(UC_HOOK_CODE,invoke,None,a,a)
        def screen():
            self.stage=self.stages.pop(0)
            self.u.mem_write(self.sym['nes_run136']+33,bytes([1,self.stage,0]))
            return 0x100
        stub('screen146',screen)
        stub('boot214_signals',lambda:6)
        stub('native_service165',lambda:not self.stop)

    def hook(self,u,pc,size,name):
        if name=='checkpoint_exchange':
            addr=u.reg_read(UC_ARM_REG_R0)
            op=u.mem_read(addr+1,1)[0]
            self.ops.append(op)
            if self.lag:
                # No valid reply while the port is held in reset.
                self.lag-=1
                u.reg_write(UC_ARM_REG_R0,0)
                u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
                return
            if op==2:self.resumes.append(self.stage)
        return super().hook(u,pc,size,name)

    def restore(self,slot=1):
        self.u.mem_write(self.sym['ff3_next_slot'],bytes([slot]))
        return self.call('nes_restore_boot_battery')

    def display(self,stages):
        self.stages=list(stages)
        return self.call(next(k for k in self.sym if k.startswith('native_boot172')),0)


def run(mode):
    disk=fat16()
    old=Boot(BASE/mode,disk)
    # Write a different first generation so choosing the wrong side is visible.
    for n in [1,0]:
        old.state[:]=BODY
        old.state[-1]^=n
        assert old.call('nes_menu_state_io',1,0,live=True)==1
        assert old.call('nes_menu_state_resume')==1
    assert disk.count(SLOT)==1
    a=Boot(BASE/mode,disk)
    assert a.restore() and a.resumes==[0] and a.state==BODY
    old_slow=Boot(BASE/mode,disk,3)
    assert not old_slow.restore() and old_slow.ops==[1]
    menu=Boot(ARM/mode,disk)
    menu.flags=0
    menu.pending_frames=2
    menu.command(1)
    menu.command(0x20)
    assert menu.drain_steps==2 and not menu.writes
    assert menu.u.mem_read(menu.sym['ff3_next_slot'],1)==bytes([1])
    assert menu.call("nes_restore_boot_battery") and menu.state==BODY and not menu.resumes
    assert menu.display([0x41,3]) and menu.resumes==[3] and not menu.writes
    result=dict(menu=dict(requests=[1,32],drained=menu.drain_steps,resume_at=menu.resumes))
    for name,lag,stages in [
        ('normal',0,[0x41,0x41,3]),('reset_busy',3,[0x41,3]),('legacy_ready',0,[3]),
        ('copy_failure',0,[0x41,0xe1]),('stop',0,[]),('held_in_reset',2048,[])]:
        m=Boot(ARM/mode,disk,lag)
        ok=m.restore()
        assert not m.writes and not m.resumes
        if name=='held_in_reset':
            assert not ok and m.ops==[0]*2048 and not any(m.state)
        else:
            assert ok and m.state==BODY and m.flags==35 and m.ops.count(6)==2146
            assert m.ops[:lag+1]==[0]*(lag+1) and m.ops.count(4)==1
            m.stop=name=='stop'
            visible=m.display(stages)
            assert not m.stages
            if name in ('copy_failure','stop'):
                assert not visible and not m.resumes and m.flags==35
            else:
                assert visible and m.resumes==[3] and not m.flags and m.state==BODY
        result[name]=dict(words=m.ops.count(6),resume_at=m.resumes,writes=m.writes)
    b=Boot(ARM/mode,disk)
    assert b.restore(0) and b.display([0x41,3]) and b.resumes==[0x41]
    result['ordinary_start']=dict(resume_at=b.resumes)
    print(mode,result,flush=True)
    return result


if __name__=='__main__':
    rows=[run(m) for m in MODES]
    assert rows[0]==rows[1]
    data=dict(slot='1b',generation=2,slot_sha256=sha256(SLOT).hexdigest(),
              prior_resume_before_receiver=True,prior_lost_first_pause_on_reset=True,
              profiles=MODES,simulated_port_and_screen=True,results=rows[0])
    (OUT/'reload.json').write_text(json.dumps(data,indent=2)+'\n')
