"""Generate the VRC6a cartridge from the checkpoint-enabled CHR ROM board."""
from shutil import copytree
from probe_vrc61078 import ROOT, OUT
from prepare_voyage1077 import OUT as PRIOR, share_word

def replace(path, old, new):
    data=path.read_text()
    assert old in data,(path,old)
    path.write_bytes(data.replace(old,new).encode())

def board():
    dest=OUT/'board'
    copytree(OUT.parent/'nes-carts1059/board-21',dest,dirs_exist_ok=True)
    share_word(dest)
    # This header has no battery. Quick slots still carry the full work RAM.
    port=dest/'nes_checkpoint_spi.sv'
    text=port.read_text()
    a=text.index('     BAT_RD,BAT_WR:')
    b=text.index('    endcase',a)
    port.write_bytes((text[:a]+text[b:]).encode())
    replace(dest/'nes_live_joint.sv','.bat_valid(bat_pending && local_rvalid)',".bat_valid(1'b0)")
    encoder=dest/'nes_geometry_sender653.sv'
    interface=encoder.read_text().split(' localparam INIT=')[0]
    encoder.write_bytes((interface+(ROOT/'rtl/vrc6_literal1078.svh').read_text()).encode())
    path=dest/'cart_nrom.sv'
    glue=path.read_text().split('// SPDX-License-Identifier: MIT')[0]
    glue=glue.replace('nes_cart1056 #(.MAPPER(21)) cartridge(','''wire work_enable;
wire [5:0] music;
vrc6a1078 cartridge(.nt_internal(vram_ce),.ram_enable(work_enable),.expansion(music),''')
    glue=glue.replace("work_ram=1'b1","work_ram=work_enable").replace('assign vram_ce=chr_ain_orig[13];','')
    # Preserve the APU polarity. A 1:1 sum of two half-scale signals leaves headroom.
    glue=glue.replace('assign audio=audio_in;',"""assign audio=(audio_in>>1) + {1'b0,~music,9'd0};""")
    path.write_bytes((glue+(ROOT/'rtl/vrc6a1078.sv').read_text()).encode())
    replace(dest/'nes_probe.sv',"64'h0015","64'h0018")
    replace(dest/'nes_probe.sv',".ext_audio('0)",".ext_audio(1'b1)")
    replace(dest/'nes_rom_spi.sv',"snapshot<={8'h83","snapshot<={8'h8d")
    replace(dest/'rtl/savestates.vhd','word_index<=35','word_index<=37')
    replace(dest/'rtl/nes.v','(prg_addr[15:12]==9 || (prg_addr[15:12]>=11 && prg_addr[15:12]<=14))',
            "(prg_addr[15:12]==13 || prg_addr[15:12]==14 || (prg_addr[15:12]==11 && prg_addr[1:0]==3))")

def arm(mode):
    dest=OUT/mode/'link'
    copytree(PRIOR/mode/'link',dest,dirs_exist_ok=True)
    src=dest/'src'
    replace(src/'nes_cartridge_header.h','if(c->mapper==21 && !c->wiring && c->prg_size==262144 && c->chr_size==131072) return 0x83;',
       '''if(!c->wiring && c->prg_size==262144 && c->chr_size==131072) {
   if(c->mapper==21)return 0x83;
   if(c->mapper==24)return 0x8d;
  }''')
    replace(src/'nes_menu_diagnostic.c','[0x83-0x7c]="m21",','[0x83-0x7c]="m21", [0x8d-0x7c]="vrc6",')
    replace(src/'nes_mmc479.h','nes_board_id==0x8c','(nes_board_id & 0xfe)==0x8c')
    for name in ('nes_checkpoint_gpio.inc','nes_menu_play.inc'):
        replace(src/name,'nes_board_id==0x82','(nes_board_id==0x82 || nes_board_id==0x8d)')
    if mode=='debug':
        for name in ('nes_checkpoint112.c','nes_menu_diagnostic.c'):
            replace(src/name,'debug1077','debug1078')
        replace(src/'nes_checkpoint112.c','DEBUG1077','DEBUG1078')
        replace(src/'nes_budget210.c','edition=1077','edition=1078')
    (src/'nes_h1_stm32.c').touch()

if __name__=='__main__':
    import sys
    for arg in sys.argv[1:]:
        if arg=='board':board()
        else:arm(arg)
