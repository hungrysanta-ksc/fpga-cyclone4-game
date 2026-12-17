# SPDX-License-Identifier: MIT
"""Allow an independently empty OAM list without programming a zero-length SNES DMA."""
from build_nes_launch1266 import build,Path,sys
from build_nes_resident1245 import contents
import shutil

def update(raw):
    r=bytearray(raw[7168:])
    assert len(r)==2048
    # Both copies of current and previous counts have already been checked.
    # Keep a bound on max(previous,current), allowing zero.
    assert r[0x29a:0x2a2]==bytes.fromhex("c9 00 00 d0 03 4c 13 a4")
    r[0x29b]=33
    r[0x29d]=0x90
    # A is 16-bit here. STA and SEP do not modify the zero flag.
    # Skip the live test and trigger for OAM only. Still read $606C and
    # commit HDMA, generation, bank and the final display acknowledgment.
    assert r[0x3ae:0x3c5]==bytes.fromhex("a5 a4 8d 45 43 e2 20 ad 60 60 d0 03 4c 13 a4 a9 10 8d 0b 42 ad 6c 60")
    assert r[0x40c:0x416]==bytes.fromhex("4c 72 a0 ff ff ff ff e2 20 a9")
    r[0x3b5:0x411]=b"\xf0\x0d"+r[0x3b5:0x40f]
    assert r[0x3c4:0x3c7]==bytes.fromhex("ad 6c 60")
    return raw[:7168]+r

def stage(b):
    shutil.copytree(Path(__file__).resolve().parents[2]/"probes/nes-window1266/fit03/inputs",b)
    p=b/"nes_port1207.sv"
    before=p.read_bytes()
    assert before.count(b"extent<=32 && extent!=0;")==1
    p.write_bytes(before.replace(b"extent<=32 && extent!=0;",b"extent<=32;"))
    # No read at all is legal with extent=0 (consumed_oam >= oam_size).
    # Check the same leading edge that retires the journal. The write
    # remains asserted after retirement, when busy and coverage are gone.
    body=p.read_bytes()
    assert body.count(b"wire premature=read_n && !write_n")==1
    assert body.count(b"(!write_n && read_n && address==24'h006062")==1
    body=body.replace(b"wire premature=read_n && !write_n",b"""reg write_sample;
always @(posedge clk)if(reset || stop)write_sample<=0;else write_sample<=!write_n;
wire command_edge=read_n && !write_n && !write_sample;
wire premature=command_edge""")
    p.write_bytes(body.replace(b"(!write_n && read_n && address==24'h006062",b"(command_edge && address==24'h006062"))
    # Register the two diagnostic mux arms in parallel with the direct
    # select, before the SPI73 monitor. Leave actual OE/DIR and data intact.
    top=b/"fxpak_nes_screen137_top.sv"
    s=top.read_text()
    i=s.index(" assign probe_on=")
    j=s.index(" assign consumer_oe=",i)
    top.write_text(s[:i]+""" (* preserve *) reg observed_cart,observed_read,observed_active,observed_idle;
 always @(posedge host_clk) begin
   observed_cart<=cart_access;
   observed_read<=!core_reset && !SNES_READ_IN;
   observed_active<=!core_reset && (probe_oe!=bus_oe_n && (probe_oe ? bus_dir : probe_dir));
   observed_idle<=!core_reset && !bus_oe_n && bus_dir;
 end
 assign probe_on=observed_cart ? observed_read : observed_active;
 assign probe_off=observed_cart ? observed_read : observed_idle;
"""+s[j:])
    # Preserve exactly the 11.904ns CDC budget at the new first stage.
    # Original drive_sync/idle_drive inputs are now host-to-host paths.
    constraints=b/"board.sdc"
    c=constraints.read_text()
    d0=" {nes_screen_status151:screen_status|drive_sync[0]}"
    d1=" {nes_screen_status151:screen_status|idle_drive[0]}"
    assert c.count(d0)==c.count(d1)==1
    constraints.write_text(c.replace(d0," observed_active observed_idle").replace(d1," observed_cart observed_read"))
    special=b/"cdc576.sdc"
    c=special.read_text()
    assert c.count(d0.strip())==2
    special.write_text(c.replace(d0.strip(),"{observed_active}"))
    raw=update(contents(b))
    (b/"sink-program.hex").write_bytes("".join(raw[i::1024][::-1].hex()+"\n" for i in range(1024)).encode())
    assert contents(b)==raw

if __name__=="__main__":raise SystemExit(build(Path(sys.argv[1]),stage))
