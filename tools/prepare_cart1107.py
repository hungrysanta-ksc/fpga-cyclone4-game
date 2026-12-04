"""NES 2.0 HKROM, MMC6, 256+256 KiB and two protected 512-byte RAM halves."""
from shutil import copytree
from pathlib import Path
from zlib import crc32
from prepare_cart1106 import ROOT,OUT as PRIOR,edit
OUT=PRIOR.with_name('nes-cart1107')
CARTS={'hkrom':(0x99,18,18,0)}
GAMES={'star':('hkrom',0x5f212b6f)}
def rom(key):
    return next(p for p in (Path.home()/'Downloads/nes2').rglob('*.nes') if crc32(p.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    target=OUT/'hkrom'
    copytree(PRIOR/'m4lc',target,dirs_exist_ok=True)
    edit(target/'nes_rom_spi.sv',("snapshot<={8'h98","snapshot<={8'h99"))
    # MMC6 is mapper 4 submapper 1. A disabled half drives zero only while
    # the other half can be read. Neither readable leaves the CPU bus open.
    edit(target/'cart_nrom.sv',
        ("flags(32'd4)","flags(32'd2097156)"),
        ("assign prg_dout = pd;","assign prg_dout = 8'd0;"),
        ("assign prg_bus_write = '0;","// Driven by the MMC6 read decoder."),
        ("MMC3 mapper(.state_lane","MMC3 mapper(.zero_half(prg_bus_write),.state_lane"),
        ("module MMC3 (input","module MMC3 (output wire zero_half,input"),
        ("assign ram_enable_a =", """assign zero_half=enable && prg_read && !prg_write && prg_ain[15:12]==4'h7 &&
                     ram6_enabled && (ram_enable[3] || ram6_enable) && !ram_enable_a;
assign ram_enable_a ="""),
        ("3'b00_0: {chr_a12_invert, prg_rom_bank_mode, ram6_enabled, bank_select} <= {prg_din[7:5], prg_din[2:0]};",
         """3'b00_0: begin
                       {chr_a12_invert, prg_rom_bank_mode, ram6_enabled, bank_select} <= {prg_din[7:5], prg_din[2:0]};
                       if(!prg_din[5]) {ram_enable,ram_protect,ram6_enable,ram6_protect} <= 0;
                     end"""),
        ("3'b01_1: {ram_enable, ram_protect, ram6_enable, ram6_protect}","3'b01_1: if(ram6_enabled) {ram_enable, ram_protect, ram6_enable, ram6_protect}"),
        ("irq_reg <= {6'd0,SaveStateBus_Din[0]};","""irq_reg <= {6'd0,SaveStateBus_Din[0]};
          {ram6_enabled,ram6_enable,ram6_protect} <= SaveStateBus_Din[3:1];"""),
        ("= {6'd0,irq_reg[0]};","= {3'd0,ram6_enabled,ram6_enable,ram6_protect,irq_reg[0]};"))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' if(!c->submapper && !c->pattern_ram && c->chr_size==131072){'
    edit(s/'nes_cartridge_header.h',(anchor,""" if(c->format==NES_20 && c->mapper==4 && c->submapper==1 && c->wiring==2 &&
    c->work_ram==0x40 && !c->pattern_ram && c->prg_size==262144 && c->chr_size==262144)return 0x99;
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"m4lc\0";',r'"m4lc\0" "hkrom\0";'),('index>=29','index>=30'))
    edit(s/'nes_mmc479.h',('return index<29;', 'return index<30;'))
    edit(s/'nes_planner211.c',('nes_board_id!=0x98)', 'nes_board_id!=0x98 && nes_board_id!=0x99)'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_text(f.read_text().replace('debug1106','debug1107'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
