"""Use the two 1102 physical readers and MMC1B/MMC3 cores for two more wirings."""
from shutil import copytree
from prepare_fme1103 import OUT as PRIOR,ROOT,edit
OUT=PRIOR.with_name('nes-cart1104')
BASE=PRIOR.with_name('nes-cart1102')
CARTS={'s1rom':(0x94,17,17,0),'m4b':(0x95,18,17,0)}

def boards():
    for name,source in [('s1rom','tf'),('m4b','m4-32')]:
        target=OUT/name
        copytree(BASE/source,target,dirs_exist_ok=True)
        edit(target/'nes_rom_spi.sv',(f"snapshot<={{8'h{('89' if name=='s1rom' else '8b')}",f"snapshot<={{8'h{CARTS[name][0]:02x}"))
    # Horizontal reset and battery WRAM. MMC3 register $A000 still owns later mirroring.
    edit(OUT/'m4b/cart_nrom.sv',("flags(32'd16388)","flags(32'd4)"))
    target=OUT/'s1rom'
    src=OUT.parent/'nes-cart1092/tb/cart_nrom.sv'
    f=target/'cart_nrom.sv'
    f.write_bytes(src.read_bytes())
    edit(target/'nes_probe.sv',("64'd4","64'd1"))
    edit(f,("wire [12:0] chr, prediction","wire [16:0] chr, prediction"),
         ("output wire [12:0] chr_address","output wire [16:0] chr_address"),
         ("assign chr_allow=1'b1;","assign chr_allow=1'b0;"),
         ("prg_conflict,has_savestate,prg_conflict_d0","prg_conflict,prg_conflict_d0"),
         ("Mapper4 integration","MMC1B integration"),
         ("assign irq=0;","assign irq=0;\nassign has_savestate=1;"),
         ("256 KiB PRG ROM, 8 KiB CHR RAM and one 8 KiB battery RAM.","128 KiB PRG ROM and 128 KiB CHR ROM."),
         ("(ppu_address[12]?chr1[0]:chr0[0]) : ppu_address[12]",
          "(ppu_address[12]?chr1:chr0) : {chr0[4:1],ppu_address[12]}"),
         ("wire chr_bit =","wire [4:0] chr_bank ="),
         ("? shifted[0] :","? shifted :"),
         ("(select_chr1 ? chr1[0] : chr0[0]);","(select_chr1 ? chr1 : chr0);"),
         ("assign predicted_chr = {new_mode ? chr_bit : select_chr1,lookahead[11:0]};",
          """wire [4:0] even_bank=commit_preview && dest==1 ? shifted : chr0;
 assign predicted_chr = {new_mode ? chr_bank : {even_bank[4:1],select_chr1},lookahead[11:0]};"""))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    anchor=' if(c->mapper==69 &&'
    edit(src/'nes_cartridge_header.h',(anchor,""" if(!c->submapper && !c->pattern_ram && c->chr_size==131072){
  if(c->mapper==1 && !c->wiring && c->prg_size==131072 &&
     (c->format==NES_INES ? c->work_ram<=1 : (c->work_ram==0 || c->work_ram==7)))return 0x94;
  if(c->mapper==4 && c->wiring==2 && c->prg_size==262144 &&
     (c->format==NES_INES ? c->work_ram<=1 : c->work_ram==0x70))return 0x95;
 }
"""+anchor))
    edit(src/'nes_menu_diagnostic.c',(r'"fme\0";',r'"fme\0" "s1rom\0" "m4b\0";'),('index>=24','index>=26'))
    edit(src/'nes_mmc479.h',('return index<24;', 'return index<26;'))
    for name in ('nes_menu_play.inc','nes_checkpoint_gpio.inc'):
        edit(src/name,('nes_board_id==0x93','nes_board_id==0x93 || nes_board_id==0x94'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=src/name
        f.write_text(f.read_text().replace('1103','1104'))
    for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    boards()
    for mode in ('debug','release'):arm(mode)
