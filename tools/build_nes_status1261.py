# SPDX-License-Identifier: MIT
"""Sample first packet and STOP together on the unused read side of $6003."""
from pathlib import Path
import sys
from build_nes_wait1260 import stage as prior,build,cart,contents,IDLE,idle,Code

STATUS=0x9b55

def idle_code():
    c=Code(IDLE)
    e,m,b=c.emit,c.absolute,c.branch
    # Entry is JMP from LDA $6000. Preserve the fast path and only
    # pause before the very first BEGIN. X and Y are both 16-bit.
    b(0xd0,"done")
    m(0xad,0x1228);m(0x0d,0x1248);b(0xd0,"empty")
    e(0xda,0x5a);m(0xa0,33)
    c.label("again")
    m(0xa2,40)
    c.label("delay")
    e(0xca);b(0xd0,"delay")
    # $80 shortens the next poll only. Limit all waits, even stuck SS.
    c.label("sample")
    e(0x88);b(0xf0,"restore")
    m(0xad,0x6003);b(0x30,"sample");b(0xf0,"again")
    c.label("restore")
    m(0x4c,STATUS)
    c.label("empty")
    e(0xa9,0)
    c.label("done")
    e(0x6b)
    return c.finish()

def optimize(image):
    rom=bytearray(image)
    assert rom[0x2700:0x2707].hex()=="20ad00604cda9b"
    pos=IDLE-0x8000
    assert rom[pos:pos+len(idle())]==idle().replace(bytes.fromhex("a22000"),bytes.fromhex("a23000"))
    code=idle_code()
    assert len(code)<=0x1bff-pos
    rom[pos:0x1bff]=code.ljust(0x1bff-pos,b"\xff")
    # Restore N/Z after PLY,PLX. Latch STOP even if it disappears before
    # the receiver polls again. $9bff is the raw clear DMA source.
    assert rom[0x1b38:0x1b40]==b"\xff"*8 and rom[0x1b55:0x1b60]==b"\xff"*11 and rom[0x1bff]==255
    rom[0x1b38:0x1b3f]=bytes.fromhex("a9018d36123a6b")
    rom[0x1b55:0x1b5e]=bytes.fromhex("7afac940f0dd29016b")
    return rom

OLD="  16'h6002:control_data=menu_status;"
NEW=OLD+"""
  // Read-only snapshot. Writes at this address still commit pad_buttons.
  16'h6003:control_data=(stop||fault) ? 8'h40 : packet_ready ? 8'h01 :
                         e1_pending ? 8'h80 : 8'h00;"""

def stage(b):
    prior(b)
    image=optimize(cart(contents(b)))
    raw=image[:0x13c0]+image[0x7fc0:]+image[0x1400:0x1c00]+image[0x2000:0x2800]
    (b/"sink-program.hex").write_bytes("".join(raw[i::1024][::-1].hex()+"\n" for i in range(1024)).encode())
    assert cart(contents(b))==image
    for name,edits in EDITS.items():
        p=b/name
        p.write_bytes(patch(name,p.read_bytes()))

EDITS={
    "nes_sink_bus165.sv":[(OLD,NEW),("input wire packet_ready,","input wire e1_pending,packet_ready,")],
    "nes_sink_bridge165.sv":[("wire ready,aw,ap,mp;","wire ready,aw,ap,mp,e1_pending;"),
        (".selected(spi_selected)",".e1_pending(e1_pending),.selected(spi_selected)"),
        (".packet_length(length),.packet_data(pd)",".e1_pending(e1_pending),.packet_length(length),.packet_data(pd)")],
    "nes_sink_spi165.sv":[("module nes_sink_spi165(","module nes_sink_spi165(output wire e1_pending,"),
        (" wire ours=command", " assign e1_pending=!ss[1] && command==8'he1 && can_write;\n wire ours=command")]
}

def patch(name,data):
    for old,new in EDITS[name]:
        assert data.count(old.encode())==1,(name,old)
        data=data.replace(old.encode(),new.encode())
    return data

if __name__=="__main__":raise SystemExit(build(Path(sys.argv[1]),stage))
