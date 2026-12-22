# SPDX-License-Identifier: MIT
"""Run the linked menu command switch and return-list copy on a sector-backed FAT16."""
import json,struct,sys
from check_ff3_sd1043 import Machine
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,
                               UC_ARM_REG_SP,UC_ARM_REG_R7,UC_ARM_REG_PC,UC_ARM_REG_LR,UC_ARM_REG_XPSR)
from prepare_boards1332 import OUT,BASE
from play_boards1332 import rom
from check_nes_pair1054 import drive


def fixture():
    disk=drive(rom('tiny').read_bytes())
    def entry(pos,name,flags,sector,size=0):
        assert len(name)==11
        disk[pos:pos+11]=name
        disk[pos+11]=flags
        struct.pack_into('<HI',disk,pos+26,sector,size)
    root=129*512
    for i in range(1,12):
        # Read-only aliases for the same test ROM.
        pos=root+i*32
        disk[pos:pos+32]=disk[root:root+32]
        disk[pos:pos+8]=f'GAME{i:04d}'.encode()
    entry(root+12*32,b'SD2SNES    ',16,1200)
    entry(root+13*32,b'BAD     NES',32,0)
    for n in (1200,1201):
        for fat in (1,65):struct.pack_into('<H',disk,fat*512+n*2,65535)
    sd=(159+1200)*512
    entry(sd,b'.          ',16,1200)
    entry(sd+32,b'..         ',16,0)
    data=b'/GBC/test.egbc\0/SNES/test.sfc\0'
    entry(sd+64,b'LASTGAMECFG',32,1201,len(data))
    disk[sd+512:sd+512+len(data)]=data
    return disk


def callsites(m,name):
    # Locate positive and negative Thumb BL displacements in this link's main().
    base=m.sym['main']&~1
    code=m.u.mem_read(base,8192)
    for i in range(0,len(code)-3,2):
        a,b=struct.unpack_from('<HH',code,i)
        if a&0xf800!=0xf000 or b&0xd000!=0xd000:continue
        sign=(a>>10)&1
        delta=((~((b>>13)^sign)&1)<<23)|((~((b>>11)^sign)&1)<<22)|((a&1023)<<12)|((b&2047)<<1)
        if base+i+4+delta-(sign<<24)==m.sym[name]&~1:yield base+i


class Menu(Machine):
    def hook(self,u,pc,size,name):
        a,b,c,d=[u.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)]
        if name=='disk_write':
            assert not self.returning and a==0 and 0<d and c+d<=16384
            self.disk[c*512:(c+d)*512]=u.mem_read(b,d*512)
            self.writes+=d
        elif name=='get_selected_name':u.mem_write(a,self.path+b'\0')
        elif name=='sram_writestrn':
            assert c==256 and b==0xff1420+256*len(self.visible)
            self.visible.append(bytes(u.mem_read(a,c)).split(b'\0')[0])
        elif name.startswith('nes_menu_diagnostic_run') or name in ('snes_menu_errmsg','load_rom'):
            self.outcome=name.split('.')[0]
            u.emu_stop()
            return
        elif name not in ('echo_mcu_cmd','status_save_from_menu','uart_putc','snes_get_mcu_param'):
            return super().hook(u,pc,size,name)
        u.reg_write(UC_ARM_REG_R0,self.index if name=='snes_get_mcu_param' else 0)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))

    def attach(self):
        self.returning=False
        self.u.mem_map(0xe000e000,4096)
        self.u.mem_write(self.sym['file_path'],b'/\0')
        for name in ('echo_mcu_cmd','status_save_from_menu','uart_putc','get_selected_name','snes_get_mcu_param',
                     'sram_writestrn','snes_menu_errmsg','load_rom',next(k for k in self.sym if k.startswith('nes_menu_diagnostic_run'))):
            addr=self.sym[name]&~1
            self.u.hook_add(UC_HOOK_CODE,self.hook,name,addr,addr)
        self.entry=next(callsites(self,'menu_main_loop'))+4
        self.dump=next(callsites(self,'cfg_dump_listed_games_for_snes'))
        self.pending=self.sym.get('pending',self.sym.get('pending.lto_priv.0'))
        for name,addr in self.sym.items():
            if name=='active' or name.startswith('active.lto_priv.'):
                self.u.mem_write(addr,b'\1')
                found=self.call('nes_diag_active')
                self.u.mem_write(addr,b'\0')
                if found:
                    self.diag=addr
                    break
        assert self.diag

    def execute(self,start,end):
        self.u.reg_write(UC_ARM_REG_SP,self.sym['__stack']-512)
        self.u.reg_write(UC_ARM_REG_XPSR,0x01000000)
        self.u.emu_start(start|1,end,count=4000000)

    def select(self,path,cmd=1,index=0,outcome='nes_menu_diagnostic_run'):
        self.returning=False
        self.u.mem_write(self.pending,b'\0')
        self.u.mem_write(self.diag,b'\0')
        self.path,self.index,self.outcome=path,index,None
        self.u.reg_write(UC_ARM_REG_R0,cmd)
        self.execute(self.entry,0x807fff0)
        assert self.outcome==outcome,(path,cmd,self.outcome)
        if outcome=='nes_menu_diagnostic_run':
            assert bytes(self.u.mem_read(self.sym['selected_rom'],len(path)+1)).lower()==path.lower()+b'\0'

    def check(self,expected):
        self.returning=True
        self.visible=[]
        self.u.mem_write(self.pending,b'\1')
        self.u.mem_write(self.diag,b'\1')
        if 'nes_return_io_begin' in self.sym:self.call('nes_return_io_begin')
        self.u.reg_write(UC_ARM_REG_R7,self.pending)
        # Execute the file/address loads, actual FAT reads and STM count store.
        debug='pending' not in self.sym
        self.execute(self.dump-(8 if debug else 6),self.dump+(10 if debug else 6))
        assert self.u.mem_read(self.sym['STM']+1,1)[0]==len(expected)
        assert self.visible==[p.rsplit(b'/',1)[-1] for p in expected],self.visible
        assert not self.call('nes_return_failed')


def long_paths(src):
    m=Menu(src,fixture())
    m.attach()
    expected=[b'/GBC/test.egbc',b'/SNES/test.sfc']
    for i in range(11):
        length=253+(i==10)
        name=b'/'+f'{i:02}'.encode()+b't'*(length-7)+b'.nes'
        old=0x0807f000
        m.u.mem_write(old,f'/GAME{i+1:04d}.NES'.encode()+b'\0')
        m.u.mem_write(m.sym['file_lfn'],name+b'\0')
        m.returning=False
        m.u.mem_write(m.diag,b'\0')
        m.u.mem_write(m.pending,b'\0')
        assert m.call('f_rename',old,m.sym['file_lfn'])==0
        before=m.writes
        m.select(name)
        if length==253:
            assert m.writes>before
            expected=([name]+expected)[:10]
        else:assert m.writes==before
        m.check(expected)
    m.select(expected[-1],4,9)
    m.check([expected[-1]]+expected[:-1])
    return True


def test(src,mode):
    prior=Menu(BASE/mode/'link/src',fixture())
    prior.attach()
    prior.select(b'/TEST.NES')
    assert prior.writes==0
    fresh=fixture()
    fresh[(159+1200)*512+64]=0xe5
    first=Menu(src,fresh)
    first.attach()
    first.select(b'/TEST.NES')
    first.check([b'/TEST.NES'])
    first.select(b'/GBC/demo.egbc',outcome='load_rom')
    first.check([b'/GBC/demo.egbc',b'/TEST.NES'])
    m=Menu(src,fixture())
    m.attach()
    # Let real FatFS create the long file name and its short alias.
    path=m.sym['file_lfn']
    fh=m.sym['file_handle']
    m.u.mem_write(path,b'/sd2snes/favorites.cfg\0')
    assert m.call('f_open',fh,path,10)==0
    favourite=b'/GAME0002.NES\0'
    m.u.mem_write(path,favourite)
    assert m.call('f_write',fh,path,len(favourite),path+64)==0
    assert m.call('f_close',fh)==0
    expected=[b'/GBC/test.egbc',b'/SNES/test.sfc']
    def add(path,cmd=1,index=0):
        m.select(path,cmd,index)
        expected[:]=([path]+[p for p in expected if path.lower()!=p.lower()])[:10]
        m.check(expected)
    add(b'/TEST.NES')
    add(b'/GAME0002.NES',6)
    add(b'/TEST.NES',4,1)
    add(b'/test.nes')
    before=bytes(m.disk)
    m.select(b'/BAD.NES',outcome='snes_menu_errmsg')
    assert bytes(m.disk)==before
    for i in range(1,12):add(f'/GAME{i:04d}.NES'.encode())
    assert m.writes and len(expected)==10
    new=Menu(src,m.disk)
    new.attach()
    new.check(expected)
    new.select(expected[9],4,9)
    new.check([expected[-1]]+expected[:-1])
    return dict(prior_writes=prior.writes,browser=True,favourite=True,recent=True,reopen=True,duplicates=True,create=True,
                egbc_dispatch=True,path_boundary=long_paths(src),
                preserves_egbc_snes=True,invalid_unchanged=True,capacity=len(expected))


if __name__=='__main__':
    root=OUT/sys.argv[1]
    report={mode:test(root/mode/'link/src',mode) for mode in ('debug','release')}
    print(report)
    (root/'recent.json').write_text(json.dumps(report,indent=2))
