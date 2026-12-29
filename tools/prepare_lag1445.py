# SPDX-License-Identifier: MIT
"""VRC7a with external battery, CHR RAM and a time-shared FM engine."""
from pathlib import Path
import math
import shutil
from prepare_boards1311 import PROBES
OUT=PROBES/'nes-window1445/lag'
BASE=PROBES/'nes-window1413/w04/fit/inputs'
SMALL=PROBES/'nes-cart1152/fit-m5s/inputs'

def patch(f,*pairs):
    data=f.read_bytes()
    for a,b in pairs:
        assert a.encode() in data,(f,a)
        data=data.replace(a.encode(),b.encode())
    f.write_bytes(data)

def rom(name,width,values,key):
    rows=[f"{len(values).bit_length()-1}'d{i}: {name} <= {width}'h{int(v)&((1<<width)-1):x};" for i,v in enumerate(values)]
    return f"reg [{width-1}:0] {name};\nalways @(posedge clk) case ({key})\n"+'\n'.join(rows)+'\nendcase\n'

def build(use_env=False,use_fm=False):
    b=OUT/('fm' if use_fm else 'env' if use_env else 'lag')
    shutil.copytree(BASE,b,dirs_exist_ok=True)
    from palette_gim1445 import compact
    compact(b)
    shutil.copyfile(SMALL/'rtl/savestates.vhd', b/'rtl/savestates.vhd')
    patch(b/'nes_rom_spi.sv', ("mu_id=8'hc1","mu_id=8'hc7"),("mu_small<=0","mu_small<=1"))
    patch(b/'nes_live_joint.sv',('wire mu_small=0','wire mu_small=1'))
    patch(b/'nes_checkpoint_spi.sv',('WORDS=5857','WORDS=2785'),('index<32768','index<8192'))
    patch(b/'nes_probe.sv', (".ext_audio('0)",".ext_audio(1'b1)"))
    patch(b/'rtl/nes.v',("prg_addr==16'h5105","prg_addr[15:12]==4'he && !prg_addr[4]"))
    # A19 of 512 KiB PRG is grounded; retain every other CDC check.
    c=b/'cdc576.sdc'
    lines=c.read_bytes().splitlines(keepends=True)
    dead=[r for r in lines if b'|address_hold[19]' in r and b'|check_response_address[19]' in r]
    assert len(dead)==2
    c.write_bytes(b''.join(r for r in lines if r not in dead))
    f=b/'cart_nrom.sv'
    header=f.read_text().split('wire [7:0] mapper_byte;')[0]
    body=Path(__file__).with_name('cart_lag1445.sv').read_text()
    ml=[1,2,4,6,8,10,12,14,16,18,20,20,24,24,30,30]
    # Integrated sine and 3 dB steps. Last level is silent.
    table=rom('wave',8,[round(122*math.sin(2*math.pi*(i%128)/128)*2**(-(i//128)/2)) if i//128!=15 else 0 for i in range(2048)],'{attenuation,angle}')
    table+=rom('factor',12,[m<<block for block in range(8) for m in ml],'{key[3:1],ratio}')
    # Mask-ROM timbre parameters from the VRC7 hardware preset table (Nuke.YKT).
    # Each entry represents hardware registers, not a note sequence.
    patches=['0000000000000000','03210506e8814227','1341140dd8f62312','11110808fab22012','31610c07a8646127','32211e06e1760128','02010600a3e2f4f4','21611d0782811107','23212217a2720117','3511250040737201','b5010f0fa8a55102','17c12407f8f82212','7123110665741816','0102d305c9950302','61630c0094c033f6','21720d00c1d55606']
    table+=rom('preset',8,b''.join(bytes.fromhex(p) for p in patches),'{voice[7:4],sub}')
    if use_env or use_fm:
        from env_lag1445 import envelope
        body=envelope(body)
    if use_fm:
        from feedback_lag1445 import feedback
        body=feedback(body,rom)
    f.write_text(header+body.replace('// GENERATE TABLES',table))
def flash():
    # Transient tint flashes must not abort a complete geometry capture.
    # Keep palette RAM, grayscale and both independent left-edge flags.
    dest=OUT/'flash'
    shutil.copytree(OUT/'fm',dest,dirs_exist_ok=True)
    patch(dest/'nes_native_frame201.sv',
          ('.emphasis(emphasis),',".emphasis(3'd0),"),
          ('.display_mask(display_mask),.palette(palette),',
           ".display_mask({3'd0,display_mask[4:0]}),.palette(palette),"))

def split_counter():
    # The 32-bit carry chain missed 168 MHz. Give the upper half
    # its own carry chain and a low-half wrap enable. Same saturating
    # serial, no change to Gray publication or the STOP barrier.
    dest=OUT/'split'
    shutil.copytree(OUT/'flash',dest,dirs_exist_ok=True)
    patch(dest/'nes_source_epoch207.sv',
          ("wire [31:0] next_serial=serial+32'd1;", "wire wrap_low=&serial[15:0];"),
          ("else begin serial<=next_serial;end", """else begin
    serial[15:0]<=serial[15:0]+16'd1;
    if(wrap_low)serial[31:16]<=serial[31:16]+16'd1;
   end"""))

def simulation():
    # As in JBR, put a bare declaration before the first read for Questa.
    dest=OUT/'live/lag'
    shutil.copytree(OUT/'fit7/inputs',dest,dirs_exist_ok=True)
    path=dest/'cart_nrom.sv'
    data=path.read_bytes()
    a=b'wire [7:0] output_wave=(half_wave && wave[7]) ? 8\'d0 : wave;'
    b=b'reg [7:0] wave;'
    assert data.count(a)==data.count(b)==1
    data=data.replace(a,b'@@@').replace(b,a).replace(b'@@@',b)
    path.write_bytes(data)
    return dest

if __name__=='__main__':
    import sys
    if 'split' in sys.argv:split_counter()
    elif 'flash' in sys.argv:flash()
    else:build('envelope' in sys.argv,'fm' in sys.argv)
