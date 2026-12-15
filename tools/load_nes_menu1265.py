# SPDX-License-Identifier: MIT
"""Exercise ROM validation and the 1258 programmer with the selected .bi3."""
from arm_nes_menu1265 import Directory,Path,sys,json,UC_HOOK_CODE,REGS
from menu_nes_live1264 import expand
from test_nes_runtime1246 import ROM
import hashlib,struct,zlib

def install(a,root):
    data=(root/"nes-m4b.bi3").read_bytes()
    a.expected=expand(data)
    assert a.expected==(root/"board.rbf").read_bytes()
    # First free entry after the two BASE slots in the FAT16 fixture.
    assert not a.image[65*512+96]
    struct.pack_into("<11sB14xHI",a.image,65*512+96,b"NES-M4B BI3",32,3000,len(data))
    for i in range(0,len(data),512):
        j=3000+i//512
        assert a.image[512+j*2:514+j*2]==bytes(2)
        struct.pack_into("<H",a.image,512+j*2,65535 if i+512>=len(data) else j+1)
        block=data[i:i+512]
        off=(63+j)*512
        a.image[off:off+len(block)]=block

def load(src,menu,candidate,dest):
    a=Directory(src)
    install(a,candidate)
    a.release()
    for cmd in (10,1):
        a.dispatch((menu/f"{cmd}.req").read_bytes())
    assert a.selection()==json.loads((menu/"selection.json").read_bytes())["profile"]
    u=a.uc
    # Enter after the CF86/CSS/checkpoint prologue. Validate the complete
    # selected ROM, then split at the programmer BL for the M4 instruction cap.
    at=0x801d9b0
    a.target=at
    path=a.sym("nes_board_file")
    def split(u,pc,size,arg):
        assert u.reg_read(REGS[0])==path
        a.trap(u,pc,size,arg)
    u.hook_add(UC_HOOK_CODE,split,begin=at,end=at)
    a.invoke("prepare_rom893",0x2000fe00,0x2000fe01)
    assert a.entry==at and not a.streaming
    crc=int.from_bytes(u.mem_read(a.sym("nes_content_crc"),4),"little")
    assert crc==zlib.crc32(ROM)
    start=len(a.sectors)
    print("verified",hex(crc),start,flush=True)
    assert a.invoke("nes_diag_fpga_pgm",path)==1
    assert a.invoke("configured",path)==1
    assert a.program[-2:]==[0,1] and a.pulses==len(a.expected)*8 and a.extra==3
    assert a.cfg==a.pulses+4 and not a.invoke("nes_return_failed")
    result=dict(crc32=hex(crc),programmed=a.pulses,extra=a.extra,irq=len(a.interrupts),
                validation_sectors=start-2,program_sectors=len(a.sectors)-start,
                rbf=hashlib.sha256(a.expected).hexdigest(),selected=a.selection())
    dest.write_text(json.dumps(result,indent=2))
    print(result)

if __name__=="__main__":load(*map(Path,sys.argv[1:]))
