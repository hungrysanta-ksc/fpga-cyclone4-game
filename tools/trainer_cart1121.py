"""Build trainer fixtures in memory, run the linked Cortex-M4 and model only peripherals."""
import json,struct,zlib
from prepare_cart1121 import OUT,PRIOR,rom,Path
from check_surom1085 import classify,drive,Machine
from check_ff3_sd1043 import UC_HOOK_CODE, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_PC, UC_ARM_REG_LR

TRAIN=bytes((i*17+3+(i>>8))&255 for i in range(512))
PATH=0x0807fc00

def trained(raw):
    h=bytearray(raw[:16])
    assert not h[6]&4
    h[6]|=4
    return bytes(h)+TRAIN+raw[16:]

class Card(Machine):
    def hook(self,u,pc,size,name):
        if name=='checkpoint_exchange':
            tx=u.mem_read(u.reg_read(UC_ARM_REG_R0),13)
            if tx[1]==8:self.offsets.append(int.from_bytes(tx[2:4],'big'))
            if self.inject and tx[1]==7 and len(self.offsets)==257:
                self.battery[0x1100]^=1
        super().hook(u,pc,size,name)

def machine(mode,raw):
    m=Card(OUT/mode/'link/src',drive(raw))
    m.offsets=[];m.inject=False
    u=m.u
    for addr,n in [(0xe000e000,4096),(0x21000000,0x3000),(0x20010000,4096)]:
        u.mem_map(addr,n)
    u.mem_write(PATH,b'0:/test.nes\0')
    assert m.call('nes_menu_select_rom',PATH)==1
    assert u.mem_read(m.sym['nes_trainer'],1)==b'\x01'
    assert u.mem_read(m.sym['nes_cart_bytes'],4)==struct.pack('<I',len(raw)-528)
    m.pages=[]
    def peripheral(cpu,pc,size,key):
        a,b,c=[cpu.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)]
        if key=='retail_write_page1054':
            off=len(m.pages)*512
            prg=raw[4]*16384
            block=raw[528+off:528+off+512]
            if off>=prg:
                block=bytes(block[j//16*16+(j&1)*8+(j%16)//2] for j in range(512))
            assert b==(off if off<prg else 0x200000+off-prg)
            assert c==512 and bytes(cpu.mem_read(a,c))==block
            m.pages.append(b)
        if key=='nes_diag_progress':m.pages.append(b)
        cpu.reg_write(UC_ARM_REG_R0,1)
        cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
    for k in ['delay_us','delay_ms','snes_reset','snes_bootprint_center','retail_write_page1054','nes_diag_progress']:
        if k in m.sym:
            a=m.sym[k]&~1
            u.hook_add(UC_HOOK_CODE,peripheral,k,a,a)
    return m

def stage(mode,raw,crc=None):
    m=machine(mode,raw)
    if mode=='debug':
        m.rom(zlib.crc32(raw) if crc is None else crc)
        m.u.mem_write(m.sym['ff3_next_slot'],b'\1')
        m.u.mem_write(m.sym['__stack'],struct.pack('<II',0x21001000,0x21001001))
        ok=m.call('prepare_rom893.constprop.0',PATH,PATH,0,0x21000000,instructions=220000000)
        assert m.pages==list(range(256,len(raw)-528+1,256))
        m.u.mem_write(m.sym['ff3_next_slot'],b'\0')
    else:
        ok=m.call('retail_stage1054',PATH,0x21000000,instructions=220000000)
        assert len(m.pages)==(len(raw)-528)//512
    assert ok==(crc is None),ok
    if ok:
        assert m.u.mem_read(m.sym['nes_content_crc'],4)==struct.pack('<I',zlib.crc32(raw))
        assert m.u.mem_read(m.sym['ptrcache']+7680,512)==TRAIN
    return m

def boot(m,ok=True):
    m.flags=3
    m.offsets=[]
    assert m.call('nes_restore_boot_battery',instructions=180000000)==ok
    assert (not m.flags)==ok

def verify(mode):
    raw=trained(rom('deja').read_bytes())
    m=stage(mode,raw)
    print(mode,'stage',len(m.pages),flush=True)
    m.battery[:]=b'\x55'*8192
    boot(m)
    assert m.offsets==list(range(4096,4608)) and m.battery==b'\x55'*4096+TRAIN+b'\x55'*3584
    m.inject=True
    boot(m,False)
    assert len(m.offsets)==257
    m.inject=False
    m.u.mem_write(m.sym['ptrcache']+7680,b'\x00')
    boot(m,False)
    assert not m.offsets
    m.flags=0
    saved=bytes(i%251 for i in range(8192))
    m.battery[:]=saved
    assert m.call('nes_menu_state_io',0,0,live=True)==1 and m.writes
    assert m.call('nes_menu_state_resume')
    m.battery[:]=bytes(8192)
    boot(m)
    assert m.battery==saved
    game=(PRIOR/'deja-gameplay.bin').read_bytes()
    m.state[:]=game
    assert m.call('nes_menu_state_io',1,0,live=True)==1
    assert m.call('nes_menu_state_resume')
    m.state[:]=bytes(len(game))
    m.u.mem_write(m.sym['ff3_next_slot'],b'\1')
    boot(m)
    assert not m.offsets and m.state==game
    if mode=='debug':
        changed=bytearray(raw);changed[527]^=1
        stage(mode,bytes(changed),zlib.crc32(raw))
    return dict(staged_blocks=len(m.pages),trainer_readback=512,failed_readback_stopped_at=257,
                ram_corruption_rejected=True,battery_priority=8192,checkpoint_priority=len(game))

def volatile(mode):
    raw=(Path.home()/'Downloads'/'test'/'Ikari 3 (J).nes').read_bytes()
    assert not raw[6]&2 and zlib.crc32(raw)==0x9a6120af
    m=stage(mode,trained(raw))
    assert m.u.mem_read(m.sym['nes_board_id'],1)==b'\x94'
    m.battery[:]=bytes(8192)
    boot(m)
    assert m.offsets==list(range(4096,4608))
    assert m.battery==bytes(4096)+TRAIN+bytes(3584)
    return len(m.offsets)

def headers(mode):
    m=machine(mode,trained(rom('deja').read_bytes()))
    ids=set()
    for folder in ('test','nes2','nes3'):
        for f in (Path.home()/'Downloads'/folder).rglob('*.nes'):
            raw=f.read_bytes()
            ident=classify(m,raw[:16],len(raw))
            h=bytearray(raw[:16]);h[6]|=4
            size=len(raw)+512
            allowed=ident in (0x94,0x95,0x96,0x97,0x98,0xa3) and ((h[7]&12)!=8 or h[10] in (7,0x70))
            assert classify(m,h,size)==(ident if allowed else 0),f
            if allowed:
                ids.add(ident)
                for n in (16,527,528,size-512,size-1,size+1):assert not classify(m,h,n)
    h=bytearray(trained(rom('deja').read_bytes())[:16]);h[7]=8;h[10]=0x70
    assert classify(m,h,655360+528)==0xa3
    for bad in (0,6,7,0x77,0x80):
        h[10]=bad
        assert not classify(m,h,655360+528)
    assert ids=={0x94,0x95,0x96,0x97,0x98,0xa3},ids
    return sorted(ids)

if __name__=='__main__':
    data={}
    for mode in ['release','debug']:
        data[mode]=dict(ids=headers(mode),volatile_readback=volatile(mode),**verify(mode))
        print(mode,data[mode],flush=True)
    (OUT/'trainer.json').write_text(json.dumps(data,indent=2))
