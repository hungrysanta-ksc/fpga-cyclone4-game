"""Validate both link products, including the small MMC5 geometry."""
from pathlib import Path
from prepare_cart1114 import OUT,PRIOR,CARTS,ARGS,rom
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,drive,classify,fat16
from audit_cart1104 import audit

def check(mode):
    menu_ids(mode,OUT,0x9d)
    d=rom('castle').read_bytes()
    m=Machine(OUT/mode/'link/src',drive(d))
    m.u.mem_map(0xe000e000,4096)
    m.u.mem_write(0x0807fc00,b'0:/test.nes\0')
    assert m.call('nes_menu_select_rom',0x0807fc00)==1
    assert m.u.mem_read(m.sym['nes_board_id'],1)[0]==0x9c
    assert not m.u.mem_read(m.sym['nes_cart_battery'],1)[0]
    assert classify(m,d[:16],len(d))==0x9c
    for index,value in [(6,0x51),(6,0x52),(6,0x54),(6,0x58),(7,8),(7,1),
                        (4,8),(5,32),(8,1),(8,2),(9,1),(10,7)]:
        h=bytearray(d[:16])
        h[index]=value
        assert classify(m,bytes(h),len(d))!=0x9c,(index,value)
    for delta in (-1,1):
        assert not classify(m,d[:16],len(d)+delta)
    print('PASS non-battery and legacy header',mode,flush=True)


def slots():
    from test_cart1114 import slot
    from check_ff12_slot1066 import ROOT_DIR,RAM,FIL,BUF,boot,load,mount_file
    import struct
    def mount(mode,disk):
        m=boot(OUT,mode,disk,rom('castle').name)
        m.rom(0x7cc9c669)
        m.state=bytearray(22280)
        m.u.mem_write(m.sym['nes_board_id'],bytes([0x9c]))
        m.u.mem_write(m.sym['nes_cart_bytes'],struct.pack('<I',393216))
        return m
    disk=fat16()
    w=mount('release',disk)
    w.u.mem_write(w.sym['ff3_writing_save'],bytes([1]))
    for path in ('/sd2snes','/sd2snes/nesstate'):
        w.u.mem_write(RAM,path.encode()+bytes(1))
        assert w.call('f_mkdir',RAM)==0
    for bank in 'ab':
        name=f'7cc9c669-60000-1{bank}-Castlevani.nsv'
        data=(Path.home()/'Downloads'/name).read_bytes()
        assert mount_file(w,ROOT_DIR+name,10)==0
        w.u.mem_write(BUF,data)
        assert w.call('f_write',FIL,BUF,len(data),RAM+256)==0
        assert int.from_bytes(w.u.mem_read(RAM+256,4),'little')==len(data)
        assert w.call('f_close',FIL)==0
        for mode in ('debug','release'):
            m=mount(mode,disk[:])
            assert load(m,0) and bytes(m.state)==slot(bank) and not m.flags
            print('PASS physical slot',bank,mode,flush=True)

if __name__=='__main__':
    for mode in ('debug','release'):check(mode)
    linked(**ARGS,state_size=22280)
    menu(OUT,CARTS)
    slots()
    for folder in ('nes2','test','nes3'):
        audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=33)
