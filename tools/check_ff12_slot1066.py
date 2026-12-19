"""Replay the physical slot on each final link, with an unavailable checkpoint port at cold start."""
import json
import struct
import zlib
from pathlib import Path
from check_ff3_sd1043 import Machine,fat16,crc8
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC,UC_ARM_REG_LR,UC_ARM_REG_R0,UC_ARM_REG_R1
from prepare_ff12_1066 import OUT,BASE
from check_cart_state1059 import state

ROOT_DIR="/sd2snes/nesstate/"
LEGACY="6f8906ad-80000-1a.nsv"
TITLE="Final Fantasy 1 & 2 (J) [!].nes"
NAMED="6f8906ad-80000-1b-Final Fant.nsv"
RAM=0x21100000
FIL=RAM+0x1000
BUF=RAM+0x2000

class ColdPort(Machine):
    def hook(self,u,pc,size,name):
        if name=='checkpoint_exchange' and self.dark:
            op=u.mem_read(u.reg_read(UC_ARM_REG_R0)+1,1)[0]
            self.early.append(op)
            self.dark-=1
            reply=bytearray(b'\xff'*13)
            if op==0 and self.dark%3:
                reply[:]=bytes(13)
                reply[0]=0x59
                reply[1]=1 if self.dark%3==1 else 3
                reply[12]=crc8(reply[:12]) ^ int(reply[1]==3)
                reply[0]=0
            u.mem_write(u.reg_read(UC_ARM_REG_R1),bytes(reply))
            u.reg_write(UC_ARM_REG_R0,1);u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
            return
        super().hook(u,pc,size,name)

def boot(root,mode,disk,title=TITLE):
    m=ColdPort(root/mode/"link/src",disk)
    m.dark=0;m.early=[];m.flags=3;m.state=bytearray(45840);m.battery=bytearray(32768)
    m.u.mem_map(RAM,0x10000)
    delay=m.sym["delay_us"]&~1
    m.u.hook_add(UC_HOOK_CODE,lambda u,*_:u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR)),None,delay,delay)
    m.rom(0x6f8906ad)
    for sym,value in (("nes_board_id",b'\x86'),("nes_cart_bytes",struct.pack("<I",524288)),("selected_rom",("/games/"+title).encode()+b'\0')):
        m.u.mem_write(m.sym[sym],value)
    return m

def mount_file(m,path,mode):
    m.u.mem_write(RAM,path.encode()+b'\0')
    return m.call('f_open',FIL,RAM,mode)

def install(m,image,filename=LEGACY):
    m.u.mem_write(m.sym['ff3_writing_save'],b'\1')
    for name in ('/sd2snes','/sd2snes/nesstate'):
        m.u.mem_write(RAM,name.encode()+b'\0')
        assert m.call('f_mkdir',RAM)==0
    install_file(m,image,filename)

def install_file(m,image,filename):
    assert mount_file(m,ROOT_DIR+filename,10)==0
    m.u.mem_write(BUF,image)
    assert m.call('f_write',FIL,BUF,len(image),RAM+256)==0
    assert struct.unpack('<I',m.u.mem_read(RAM+256,4))[0]==len(image)
    assert m.call('f_close',FIL)==0

def load(m,dark):
    m.u.mem_write(m.sym['ff3_next_slot'],b'\1')
    m.dark=dark
    return m.call('nes_restore_boot_battery')

def main():
    image=(Path.home()/'Downloads'/LEGACY).read_bytes()
    fields=struct.unpack_from('<9I',image)
    assert fields[:7]==(0x5353454e,1,0x6f8906ad,524288,1,45840,1)
    assert fields[7:]==(zlib.crc32(image[36:]),zlib.crc32(image[:32])) and len(image)==45876
    disk=fat16();install(boot(BASE,'release',disk),image)
    results={}
    for mode in ('debug','release'):
        old=boot(BASE,mode,disk[:])
        assert not load(old,72) and old.early==[1], old.early
        card=disk[:]; m=boot(OUT,mode,card)
        assert load(m,72) and m.early==[0]*72 and bytes(m.state)==image[36:] and not m.flags
        # Create a new B bank, then reuse the slot after the ROM is renamed.
        m.state[-1]^=0x55
        newer=bytes(m.state)
        assert m.call('nes_menu_state_io',1,0,live=True)==1
        assert mount_file(m,ROOT_DIR+NAMED,1)==0 and m.call('f_close',FIL)==0
        m=boot(OUT,mode,card,'Renamed.nes')
        assert load(m,1) and bytes(m.state)==newer
        upgraded=card[:]
        again=boot(OUT,mode,upgraded)
        assert load(again,0)
        assert again.call('nes_menu_state_io',1,0,live=True)==1
        assert mount_file(again,ROOT_DIR+LEGACY,1)==4
        assert mount_file(again,ROOT_DIR+NAMED.replace('-1b-','-1a-'),1)==0 and again.call('f_close',FIL)==0
        pattern=bytes((i ^ (i>>8) ^ (i>>13))&255 for i in range(32768))
        again.battery[:]=pattern
        assert again.call('nes_menu_state_io',0,0,live=True,instructions=480000000)==1
        assert mount_file(again,ROOT_DIR+NAMED.replace('-1b-','-0a-'),1)==0 and again.call('f_close',FIL)==0
        save_free=again.free
        again=boot(OUT,mode,upgraded,'Other name.nes')
        assert again.call('nes_restore_boot_battery',instructions=720000000) and bytes(again.battery)==pattern
        # Two copied files claiming the same B bank must not authorize writes.
        ambiguous=boot(OUT,mode,card[:])
        ambiguous.u.mem_write(ambiguous.sym['ff3_writing_save'],b'\1')
        assert mount_file(ambiguous,ROOT_DIR+NAMED.replace('Final Fant','Copy'),10)==0
        assert ambiguous.call('f_close',FIL)==0
        known_writes=ambiguous.writes
        assert not load(ambiguous,0) and known_writes==ambiguous.writes
        # Corrupt just B: header remains intact, CRC must recover legacy A.
        # Avoid matching padding or another identical sector. Damage via FatFS instead.
        m.flags=3;m.u.mem_write(m.sym['ff3_writing_save'],b'\1')
        assert mount_file(m,ROOT_DIR+NAMED,2)==0 and m.call('f_lseek',FIL,len(image)-1)==0
        m.u.mem_write(BUF,b'\xa7' if newer[-1]!=167 else b'\x33')
        assert m.call('f_write',FIL,BUF,1,RAM+256)==0 and m.call('f_close',FIL)==0
        m=boot(OUT,mode,card)
        assert load(m,0) and bytes(m.state)==image[36:]
        dead=boot(OUT,mode,card);assert not load(dead,1025) and dead.early==[0]*1024 and not dead.writes
        results[mode]=dict(old_first_command="PAUSE",cold_status_polls=72,restored_bytes=45840,
                          live_save_stack_free_bytes=save_free,
                          renamed_rom=True,inactive_legacy_relabeled=True,battery_bytes=32768,corrupt_bank_recovered=True,ambiguous_bank_stopped=True,timeout_polls=1024)
    for name,board,crc,rom_size,length in (("Zelda2",0x85,0x5696ba15,262144,21264),("DQ4",0x84,0x9ac62bb9,1048576,22280)):
        results[name]=dict(restored_checkpoint_bytes=state(board,crc,rom_size,length,root=OUT))
    (OUT/'slot.json').write_text(json.dumps(results,indent=2))
    print(results)
if __name__=='__main__':main()
