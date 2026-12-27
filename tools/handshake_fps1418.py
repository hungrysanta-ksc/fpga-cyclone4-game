# SPDX-License-Identifier: MIT
"""Run the linked battery, boot, and RESUME decisions with instrumented I/O."""
from prepare_fps1418 import OUT,ARM
from prepare_fps1414 import AXD_IDS
from replay_fps1404 import flow
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC,UC_ARM_REG_LR,UC_ARM_REG_R0,UC_ARM_REG_R1
import json
def crc(buf):
    a=0
    for v in buf:
        a^=v
        for i in range(8):
            a=((a<<1)^(7 if a&128 else 0))&255
    return a

def check(root,mode):
    s=flow.Track(root,mode,flow.layout(root,mode))
    sym=s.symbols
    def put(k,x):s.uc.mem_write(sym[k],bytes([x]))
    def get(k):return s.uc.mem_read(sym[k],1)[0]
    def stub(key,callback):
        def invoke(u,pc,size,user):
            u.reg_write(UC_ARM_REG_R0,int(callback(u))&0xffffffff)
            u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
        addr=sym[key]&~1
        s.uc.hook_add(UC_HOOK_CODE,invoke,begin=addr,end=addr)
    def screen(u):
        nonlocal stage
        assert stages
        stage=stages.pop(0)
        u.mem_write(sym['nes_run136']+33,bytes([1,stage,0]))
        return 0x100
    def transfer(u):
        nonlocal held
        p=u.reg_read(UC_ARM_REG_R0)
        rx=u.reg_read(UC_ARM_REG_R1)
        b=bytes(u.mem_read(p,13))
        assert b[0]==89 and b[1] in (0,2) and crc(b[:12])==b[12]
        replies.append([stage,b[1]])
        result=bytes([89,3 if held else 0])+bytes(10)
        u.mem_write(rx,result+bytes([crc(result)^int(fault=='crc')]))
        if b[1]==2:
            assert held
            held=False
        return True
    stub('screen146',screen)
    stub('boot214_signals',lambda u:6)
    stub('native_service165',lambda u:fault!='stop')
    stub('delay_us',lambda u:0)
    if 'dq4_new_session' in sym:stub('dq4_new_session',lambda u:0)
    stub('nes_state_pause',lambda u:1)
    stub('nes_menu_state_io',lambda u:-1 if fault=='battery' else 1)
    stub('nes_no_battery',lambda u:0)
    stub('checkpoint_exchange',transfer)
    boot=next(k for k in sym if k.startswith('native_boot172'))
    rows={}
    for name,board,slot,seq,fault in [
        *((f'axd-{k:02x}',k,0,[1,65,65,2,3],'') for k in AXD_IDS),
        ('axd_old',0xa4,0,[1,2,3],''),
        ('axd_fault',0xa4,0,[1,65,3],'crc'),
        ('axd_stop',0xa4,0,[65,3],'stop'),
        ('axd_copy',0xa4,0,[1,225],'copy'),
        ('axd_slot',0xa4,1,[1,65,3],''),
        ('ordinary',0xa0,0,[1,1,65,65,65,2,3],''),
        ('large',0x9f,0,[1,65,2,3],''),
        ('other_ram_page',0x88,0,[65,3],''),
        ('old',0xa0,0,[1,2,3],''),
        ('other_board',0xa7,0,[1,2,3],''),
        ('load',0xa0,1,[1,65,2,3],''),
        ('crc',0xa0,0,[1,65,3],'crc'),
        ('stop',0xa0,0,[65,3],'stop'),
        ('copy',0xa0,0,[1,225],'copy'),
        ('battery',0xa0,0,[1,65,3],'battery')]:
        replies=[];stages=list(seq);held=True;stage=0
        for k,v in [('gpio_owned',1),('nes_board_id',board),('ff3_next_slot',slot),
                    ('rendezvous1404',0),('nes_trainer',0),('nes_boot_probe798',0)]:
            put(k,v)
        start=s.call('nes_restore_boot_battery',[])
        assert bool(start)==(fault!='battery'),(name,start,replies)
        before=get('rendezvous1404')
        ok=start and s.call(boot,[0])
        resume=[v for v,cmd in replies if cmd==2]
        expected=[] if fault else [0 if slot or board==0xa7 else 3 if name in ('old','axd_old') else 65]
        assert resume==expected and bool(ok)==(not fault) and held==bool(fault),(name,before,ok,replies)
        rows[name]=dict(deferred=bool(before),resume_at=resume,ready=bool(ok))
    return rows

if __name__=='__main__':
    root=ARM
    rows=[check(root,m) for m in ('debug','release')]
    assert rows[0]==rows[1]
    (root/'handshake.json').write_text(json.dumps(rows[0],indent=2))
    print('PASS',len(rows[0]),'cases x 2 links')
