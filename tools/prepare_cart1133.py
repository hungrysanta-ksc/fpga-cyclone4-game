"""A shared, configurable 128/128 KiB Taito board."""
from play_cart1133 import OUT,PRIOR,CARTS,GAMES,rom,ARGS,ROOT,Path,crc32
from prepare_cart1129 import edit,copytree

def board():
    b=OUT/'t48'
    copytree(PRIOR/'tf',b,dirs_exist_ok=True)
    f=b/'cart_nrom.sv'
    old=f.read_text()
    f.write_text(old[old.index('module cart_top('):old.index('wire [18:0] game148_chr_offset;')]+
                 (ROOT/'tests/nes-functional/taito1133.svh').read_text())
    edit(b/'nes_probe.sv',('input wire cart_ppu_ready,','input wire [1:0] taito_config,\ninput wire cart_ppu_ready,'),
        ("64'd4","{48'd0,taito_config,6'd0,taito_config[1] ? 8'd48 : 8'd33}"))
    edit(b/'nes_live_joint.sv',('nes_probe dut(.*);','''wire [1:0] taito_raw;
 (* altera_attribute="-name SYNCHRONIZER_IDENTIFICATION FORCED_IF_ASYNCHRONOUS" *) reg [1:0] taito_meta,taito_config;
 always @(posedge clk)begin taito_meta<=taito_raw;taito_config<=taito_meta;end
 nes_probe dut(.*);'''),('nes_spi_boot loader_boot(','nes_spi_boot loader_boot(.taito_config(taito_raw),'))
    edit(b/'nes_spi_boot.sv',('output wire rom_chr32,','output wire [1:0] taito_config,output wire rom_chr32,'),
        ('control(.check_enable','control(.taito_config(taito_config),.check_enable'))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h89","snapshot<={8'ha8"),
        ('output reg load_begin,','output reg [1:0] taito_config,output reg load_begin,'),
        ('checked_data<=0;load_chr32<=0;', 'checked_data<=0;load_chr32<=0;taito_config<=0;'),
        ('pending_command==0)load_chr32<=pending_arg[0];','pending_command==0)begin load_chr32<=pending_arg[0];taito_config<={pending_arg[2],pending_arg[3]};end'),
        ('(arg!=2 && arg!=3)',"((arg&8'hf2)!=8'h02)"))
    with (b/'board.sdc').open('a') as sdc:
        for i in range(2):
            path=f" -from [cdc181_exact {{nes_live_joint:core|nes_spi_boot:loader_boot|nes_rom_spi_check:control|taito_config[{i}]}}] -to [cdc181_exact {{nes_live_joint:core|taito_meta[{i}]}}]\n"
            sdc.write("\nset_max_delay 11.904"+path+"set_false_path -hold"+path)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' if(c->mapper==69 &&'
    edit(s/'nes_cartridge_header.h',(anchor,''' if((c->mapper==33 || c->mapper==48) && !c->submapper && !c->diskdude &&
    c->wiring<=1 && c->prg_size==131072 && c->chr_size==131072 &&
    !c->work_ram && !c->pattern_ram)return 0xa8;
'''+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"nr0\0";',r'"nr0\0" "t48\0";'),('index>=44','index>=45'))
    edit(s/'nes_mmc479.h',('return index<44;', 'return index<45;'),
         ('nes_board_id==0xa7 || nes_board_id==0xa6','nes_board_id==0xa8 || nes_board_id==0xa7 || nes_board_id==0xa6'),
         ('#define NES_BEGIN_SIZE ((', '#define NES_BEGIN_SIZE (nes_board_id==0xa8 ? nes_ux_config : ('))
    # CRC is already computed over the entire SD image before BEGIN.
    file,crc=('nes_h1_stm32.c','expected_crc') if mode=='debug' else ('nes_retail_preload1054.inc','~crc')
    needle=f' if(nes_board_id==0x81 && {crc}==0x6118313fu)nes_nr_vertical=1;'
    edit(s/file,(needle,f""" if(nes_board_id==0xa8){{
  nes_ux_config=((header[6]&1u)<<3)|((header[7]&0xf0u)==0x30u ? 4u : 0u);
  if({crc}==0xe97c51a4u)nes_ux_config=4u;
 }}
{needle}"""))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1132',b'debug1133').replace(b'DEBUG1132',b'DEBUG1133').replace(b'edition=1132',b'edition=1133'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
