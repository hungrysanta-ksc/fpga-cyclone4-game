"""Parameterize standard and battery-backed UxROM at validated SPI BEGIN."""
from prepare_cart1123 import ROOT,edit,Path,copytree,crc32,OUT as UN
from prepare_cart1128 import OUT as PRIOR
from shutil import copyfile
OUT=PRIOR.with_name('nes-cart1129')
CARTS={'unh':(0xa4,17,13,0),'uorb':(0x9d,18,13,1)}
GAMES={'air':('unh',0x8db59be8),'contra':('unh',0xc50a8304),'duck':('unh',0x2c0bab06),
       'momo':('uorb',0x69a50c6b),'argos':('uorb',0x4901a0c1)}
def rom(key):
    root=Path.home()/'Downloads'/('nes2' if key=='duck' else 'nes3' if key=='argos' else 'nes4')
    return next(f for f in root.glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    b=OUT/'unh'
    copytree(UN/'unh',b,dirs_exist_ok=True)
    edit(b/'cart_nrom.sv',
        ('// Three-bit UNROM latch.',"""// BEGIN latches PRG log2 minus 15, direct-write and CIRAM orientation.
wire [3:0] page_mask=4'hf >> ~flags[19:18];
wire direct_write=flags[17];
// UNROM/UOROM latch."""),
        ('reg [2:0] page','reg [3:0] page'),
        ('page<=SaveStateBus_Din[2:0];','page<=SaveStateBus_Din[3:0]&page_mask;'),
        ('page<=prg_din[2:0];','page<=prg_din[3:0]&page_mask;'),
        ("61'd0,page","60'd0,page"),
        ('prg_conflict=prg_ain[15];','prg_conflict=prg_ain[15] && !direct_write;'),
        ("{8'd0,(prg_ain[14] ? 3'h7 : page)","{7'd0,(prg_ain[14] ? page_mask : page)"),
        ('vram_a10=chr_ain_orig[11];','vram_a10=flags[16] ? chr_ain_orig[10] : chr_ain_orig[11];'),
        ("{11'h740,chr_ain_orig[11],","{11'h740,vram_a10,"))
    edit(b/'rtl/nes.v',('cart_ce && prg_write && prg_addr[15]) ||','cart_ce && prg_write && prg_conflict) ||'),
         ('((mr_int && prg_allow) || mw_int);','((mr_int && prg_allow) || (mw_int && prg_conflict));'))
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire [3:0] ux_config,'),
         ("64'h8002","{44'd0,ux_config,16'h8002}"),("21'h01ffff","21'h03ffff"))
    edit(b/'nes_live_joint.sv',('nes_probe dut(.*);','''wire [3:0] ux_config_raw;
 (* altera_attribute="-name SYNCHRONIZER_IDENTIFICATION FORCED_IF_ASYNCHRONOUS" *) reg [3:0] ux_meta,ux_config;
 always @(posedge clk)begin ux_meta<=ux_config_raw;ux_config<=ux_meta;end
 nes_probe dut(.*);'''),('nes_spi_boot loader_boot(','nes_spi_boot loader_boot(.ux_config(ux_config_raw),'))
    edit(b/'nes_spi_boot.sv',('output wire rom_chr32,','output wire [3:0] ux_config,output wire rom_chr32,'),
        ('control(.check_enable','control(.ux_config(ux_config),.check_enable'),
        ('nes_rom_boot boot(','''wire [19:0] ux_total=20'h08000 << ux_config[3:2];
 nes_rom_boot boot(.ux_total(ux_total),'''),
        ('content_lifetime(.mem_clk','content_lifetime(.ux_total(ux_total),.mem_clk'))
    edit(b/'nes_rom_spi.sv',('output reg load_begin,','output reg [3:0] ux_config,output reg load_begin,'),
        ('checked_data<=0;load_chr32<=0;', 'checked_data<=0;load_chr32<=0;ux_config<=0;'),
        ('pending_command==0)load_chr32<=pending_arg[0];',
         "pending_command==0)begin load_chr32<=pending_arg[0];ux_config<=pending_arg[5:2]^4'b1000;end"),
        ('(arg!=2 && arg!=3)',"((arg&8'hc2)!=8'h02)"))
    for unit in ('nes_rom_loader','nes_rom_boot'):
        edit(b/(unit+'.sv'),('input wire load_begin,','input wire [19:0] ux_total,input wire load_begin,'),
             ("20'h20000;","ux_total;"))
    edit(b/'nes_rom_boot.sv',('loader(.check_loaded','loader(.ux_total(ux_total),.check_loaded'))
    edit(b/'nes_rom_loader.sv',("loaded_bytes[19:8]==12'h1ff","loaded_bytes[19:8]==(ux_total[19:8]-12'd1)"))
    edit(b/'nes_source_epoch207.sv',('input wire [19:0] loaded_bytes','input wire [19:0] ux_total,loaded_bytes'),
         ("loaded_bytes!=20'h20000","loaded_bytes!=ux_total"))
    edit(b/'nes_rom_service.sv',("cpumem_addr<25'h20000","cpumem_addr<25'h40000"))
    with (b/'board.sdc').open('a') as f:
        for i in range(4):
            path=f" -from [cdc181_exact {{nes_live_joint:core|nes_spi_boot:loader_boot|nes_rom_spi_check:control|ux_config[{i}]}}] -to [cdc181_exact {{nes_live_joint:core|ux_meta[{i}]}}]\n"
            f.write("\nset_max_delay 11.904"+path+"set_false_path -hold"+path)

        f.write('\nset_max_delay 5.1 -from [cdc181_exact {nes_live_joint:core|nes_spi_boot:loader_boot|nes_rom_boot:boot|nes_rom_loader:loader|fault}] -to [cdc181_exact {nes_screen_status151:screen_status|drive_sync[0]}]\n')

def battery():
    b=OUT/'uorb'
    copytree(OUT.with_name('nes-cart1116')/'uorb',b,dirs_exist_ok=True)
    edit(b/'cart_nrom.sv',('prg_conflict=prg_ain[15];','prg_conflict=prg_ain[15] && !flags[17];'))
    copyfile(OUT/'unh/rtl/nes.v',b/'rtl/nes.v')
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire ux_direct,'),
         ("64'hc002","{46'd0,ux_direct,17'h0c002}"))
    edit(b/'nes_live_joint.sv',('nes_probe dut(.*);',"""wire ux_direct_raw;
 (* altera_attribute="-name SYNCHRONIZER_IDENTIFICATION FORCED_IF_ASYNCHRONOUS" *) reg ux_meta,ux_direct;
 always @(posedge clk)begin ux_meta<=ux_direct_raw;ux_direct<=ux_meta;end
 nes_probe dut(.*);"""),('nes_spi_boot loader_boot(','nes_spi_boot loader_boot(.ux_direct(ux_direct_raw),'))
    edit(b/'nes_spi_boot.sv',('output wire rom_chr32,','output wire ux_direct,output wire rom_chr32,'),
         ('control(.check_enable','control(.ux_direct(ux_direct),.check_enable'))
    edit(b/'nes_rom_spi.sv',('output reg load_begin,','output reg ux_direct,output reg load_begin,'),
         ('checked_data<=0;load_chr32<=0;', 'checked_data<=0;load_chr32<=0;ux_direct<=0;'),
         ('pending_command==0)load_chr32<=pending_arg[0];',
          'pending_command==0)begin load_chr32<=pending_arg[0];ux_direct<=pending_arg[3];end'),
         ('(arg!=2 && arg!=3)',"((arg&8'hf6)!=8'h02)"))
    with (b/'board.sdc').open('a') as f:
        path=" -from [cdc181_exact {nes_live_joint:core|nes_spi_boot:loader_boot|nes_rom_spi_check:control|ux_direct}] -to [cdc181_exact {nes_live_joint:core|ux_meta}]\n"
        f.write("\nset_max_delay 11.904"+path+"set_false_path -hold"+path)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    p=s/'nes_cartridge_header.h'
    src=p.read_text()
    src=src[:src.index(' if(c->format==NES_20 && c->mapper==2 &&')]+""" if(c->mapper==2 && c->wiring==3 && c->prg_size==262144 && !c->chr_size &&
    (c->format==NES_INES ? c->work_ram<=1 :
       (c->submapper<=2 && c->work_ram==0x70 && c->pattern_ram==7)))return 0x9d;
"""+src[src.index(' if(c->mapper==118'):]
    p.write_text(src[:src.index(' /* 8 x 16 KiB UNROM')]+""" /* Non-battery UxROM. The separate battery profile precedes this rule. */
 if(c->mapper==2 && c->wiring<=1 && !c->chr_size && c->submapper<=2 &&
    c->prg_size>=32768 && c->prg_size<=262144 && !(c->prg_size&(c->prg_size-1)) &&
    (c->format==NES_INES ? c->work_ram<=1 : (!c->work_ram && c->pattern_ram==7)))return 0xa4;
"""+src[src.index(' if(c->format==NES_INES && !c->diskdude && c->mapper==5'):])
    edit(s/'nes_menu_diagnostic.c',('nes_nr_vertical,nes_cn_direct;', 'nes_nr_vertical,nes_cn_direct,nes_ux_config;'),
         ('nes_nr_vertical=header[6]&1u;',"""nes_nr_vertical=header[6]&1u;
   if(id==0xa4 || id==0x9d) {
    unsigned sub=(header[7]&12u)==8u ? header[8]>>4 : 0;
    unsigned direct=sub==1 || (!sub && nes_prg_bytes==262144);
    unsigned shape=nes_prg_bytes==32768 ? 2 : nes_prg_bytes==65536 ? 3 : nes_prg_bytes==131072 ? 0 : 1;
    nes_ux_config=(direct<<3) | (id==0x9d ? 0 : (shape<<4)|(nes_nr_vertical<<2));
   }"""))
    edit(s/'nes_mmc479.h',('#define NES_BEGIN_SIZE (',"""/* The zero encoding preserves the original horizontal UNROM BEGIN. */
extern uint8_t nes_ux_config;
#define NES_BEGIN_SIZE ((nes_board_id==0xa4 || nes_board_id==0x9d) ? nes_ux_config : """))
    edit(s/'nes_savefile.c',('return ((nes_board_id==0xa7', 'return ((nes_board_id==0xa4 && (id.rom_bytes==0x8000u || id.rom_bytes==0x10000u)) || (nes_board_id==0xa7'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1128',b'debug1129').replace(b'DEBUG1128',b'DEBUG1129').replace(b'edition=1128',b'edition=1129'))
    for f in s.glob('nes_*.c'):f.touch()

def samples():
    for key in GAMES:
        old=UN.with_name('nes-cart'+str(dict(duck=1110,momo=1122,argos=1116).get(key,1123)))
        for sub in ('','following'):
            d=OUT/sub
            d.mkdir(exist_ok=True)
            for ext in ('.trace','.png','-raw.trace'):
                src=old/sub/(key+ext)
                if src.exists():copyfile(src,d/src.name)

if __name__=='__main__':
    board()
    battery()
    samples()
    for mode in ('debug','release'):arm(mode)
