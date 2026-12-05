"""Battery UxROM with bus conflicts and TxSROM with CHR-controlled CIRAM."""
from prepare_cart1115 import ROOT,OUT as PRIOR,edit,Path,copytree,crc32
OUT=PRIOR.with_name('nes-cart1116')
CARTS={'uorb':(0x9d,18,13,1),'txs':(0x9e,18,18,0)}
GAMES={'argos':('uorb',0x4901a0c1),'arma':('txs',0x5a42bbb4)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes3').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def boards():
    b=OUT/'txs'
    copytree(OUT.with_name('nes-cart1106')/'m4lc',b,dirs_exist_ok=True)
    edit(b/'cart_nrom.sv',(".flags(32'd4)",".flags(32'd118)"))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h98","snapshot<={8'h9e"))
    b=OUT/'uorb'
    copytree(OUT.with_name('nes-cart1110')/'uorom',b,dirs_exist_ok=True)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h9a","snapshot<={8'h9d"))
    edit(b/'cart_nrom.sv',('assign prg_aout=',"""wire work_ram=prg_ain[15:13]==3'b011;
assign prg_conflict=prg_ain[15];
assign prg_aout="""),
         ('                prg_ain[15] ?',"""                work_ram ? (25'h3c0000 | prg_ain[12:0]) :
                prg_ain[15] ?"""),
         ('assign prg_allow=','assign prg_allow=work_ram || '),
         ('irq,prg_bus_write,prg_conflict,prg_conflict_d0','irq,prg_bus_write,prg_conflict_d0'))
    edit(b/'rtl/nes.v',('assign rom_cpu_address_valid=mr_int && prg_addr[15] && prg_allow;',
                         'assign rom_cpu_address_valid=prg_addr[15] && ((mr_int && prg_allow) || mw_int);'),
         ('assign rom_cpu_sample=((', 'assign rom_cpu_sample=(cart_ce && prg_write && prg_addr[15]) || (('))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' /* Legacy unspecified conflicts'
    edit(s/'nes_cartridge_header.h',(anchor,""" if(c->format==NES_20 && c->mapper==2 && c->submapper==2 && c->wiring==3 &&
    c->prg_size==262144 && !c->chr_size && c->work_ram==0x70 && c->pattern_ram==7)return 0x9d;
 if(c->mapper==118 && !c->submapper && !(c->wiring&~1u) && !c->pattern_ram &&
    c->prg_size==262144 && c->chr_size==262144 &&
    (c->format==NES_INES ? c->work_ram<=1 : (c->work_ram==0 || c->work_ram==7)))return 0x9e;
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"ex5s\0";',r'"ex5s\0" "uorb\0" "txs\0";'),('index>=33','index>=35'))
    edit(s/'nes_mmc479.h',('return index<33;', 'return index<35;'),
         ('nes_board_id==0x9c ||','nes_board_id==0x9c || nes_board_id==0x9e ||'),
         ('return index<31 &&','return index==33 || (index<31 &&'),('>> index)&1u);','>> index)&1u));'))
    edit(s/'nes_planner211.c',('nes_board_id!=0x98 &&','nes_board_id!=0x98 && nes_board_id!=0x9e &&'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_text(f.read_text().replace('debug1115','debug1116'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    boards()
    for mode in ('debug','release'):arm(mode)
