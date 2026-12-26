# SPDX-License-Identifier: MIT
"""Linked debug log writer on a persistent FAT16 volume. Model reset, SPI and disk I/O."""
from check_ff3_sd1043 import Machine,fat16,struct,UC_HOOK_CODE,UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_PC,UC_ARM_REG_LR
from check_ff12_slot1066 import RAM,BUF,FIL,mount_file
from prepare_fps1369 import OUT,BASE
import json,sys
from unicorn import UC_HOOK_MEM_INVALID
class SD(Machine):
    def hook(self,u,pc,size,name):
        if name!='disk_write':return super().hook(u,pc,size,name)
        a,b,c,d=[u.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)]
        assert not a and d and (c+d)*512<=len(self.disk)
        self.disk[c*512:(c+d)*512]=u.mem_read(b,d*512)
        u.reg_write(UC_ARM_REG_R0,0)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    def setup(self):
        u=self.u
        u.mem_write(self.sym['active.lto_priv.1'],b'\1') # nes_diag_begin after LTO
        u.mem_map(RAM,65536)
        u.mem_map(0xe000e000,4096)
        u.mem_map(0x40013000,4096)
        u.mem_map(0x42088000,4096)
        def fixed(u,pc,size,x):
            u.reg_write(UC_ARM_REG_R0,x)
            u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
        for name in ('nes_diag_active','get_snes_reset','nes_cf86_check094','nes_cf86_failed094'):
            a=self.sym[name]&~1
            u.hook_add(UC_HOOK_CODE,fixed,int(name!='nes_cf86_failed094'),a,a)
        u.hook_add(UC_HOOK_MEM_INVALID,lambda u,t,a,*args:print(hex(a),hex(u.reg_read(UC_ARM_REG_PC))))
        self.save=next(k for k in self.sym if k.startswith('save_report'))
    def read(self,path):
        assert mount_file(self,path,1)==0,path
        n=0
        while n<16384:
            assert self.call('f_read',FIL,BUF+n,512,RAM+256,instructions=2000000)==0
            got=struct.unpack('<I',self.u.mem_read(RAM+256,4))[0]
            n+=got
            if got<512:break
        assert self.call('f_close',FIL)==0
        return bytes(self.u.mem_read(BUF,n))
    def one(self,n):
        self.rom(0x23602799+n)
        self.u.mem_write(self.sym['ptrcache'],bytes([n+1])*7616)
        self.u.mem_write(self.sym['nes_run136'],bytes([n+1])*328)
        assert self.call('nes_checkpoint_begin112')==1
        self.u.mem_write(RAM,b'PREPARED_RESET_HELD\0')
        self.call(self.save,RAM,1)
        self.u.mem_write(RAM,b'MENU_PREPARED\0')
        assert self.call('nes_checkpoint112',RAM,65536,65536)==1
        group=[self.read(s) for s in paths(n,self.edition)]
        assert len(group[0])==1024 and b'seq=0 stage=ENTRY_SD_READY' in group[0][:512]
        assert b'seq=1 stage=MENU_PREPARED' in group[0][512:]
        assert ('crc=%08x'%(0x23602799+n)).encode() in group[1]
        assert group[2]==bytes([n+1])*328 and group[3]==bytes([n+1])*7616
        print(n,list(map(len,group)))
        return group
def paths(n,edition=1369):
    suffix=f' ({n})' if n else ''
    return [f'/sd2snes/nes-{k}-debug{edition}{suffix}.'+('txt' if i<2 else 'bin')
            for i,k in enumerate(('progress','game-last','stop','frame'))]
def test(root,edition=1369):
    src=root/'debug/link/src'
    disk=fat16()
    m=SD(src,disk)
    m.edition=edition
    m.setup()
    m.u.mem_write(RAM,b'/sd2snes\0')
    assert m.call('f_mkdir',RAM)==0
    saved={n:m.one(n) for n in range(3)}
    for n in (3,5,6,7,8,9):
        assert mount_file(m,paths(n,edition)[n%4],6)==0
        assert m.call('f_close',FIL)==0
    m=SD(src,disk)
    m.edition=edition
    m.setup()
    for n in (4,10):saved[n]=m.one(n)
    for n,group in saved.items():
        assert [m.read(s) for s in paths(n,edition)]==group
    for n in (3,5,6,7,8,9):assert m.read(paths(n,edition)[n%4])==b''
    (root/'fat.json').write_text(json.dumps(dict(continuous=[0,1,2],after_remount=[4,10],partial=[3,5,6,7,8,9],prior_preserved=True)))
if __name__=='__main__':test(OUT/sys.argv[1])
