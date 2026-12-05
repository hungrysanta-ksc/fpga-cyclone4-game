"""One NROM bitstream, selectable 16/32 KiB PRG and CIRAM wiring."""
from prepare_cart1124 import ROOT, OUT as PRIOR, edit, Path, copytree, crc32
OUT=PRIOR.with_name('nes-cart1125')
CARTS={'nr0':(0xa7,15,13,1)}
GAMES={'boko':('nr0',0xbdf55be5)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes4').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board(name):
    b=OUT/name
    copytree(PRIOR/'fm1',b,dirs_exist_ok=True)
    f=b/'cart_nrom.sv'
    old=f.read_text()
    f.write_text(old[:old.index('// FME-7')]+"""
// BEGIN configuration stays stable from reset through the entire game.
// flags[15] mirrors 16 KiB PRG, flags[14] selects vertical mirroring.
assign SaveStateBus_Dout=0;
assign prg_aout=prg_ain<16'h2000 ? {14'h700,prg_ain[10:0]} :
    {10'd0,prg_ain[14] & ~flags[15],prg_ain[13:0]};
assign prg_allow=prg_ain<16'h2000 || (prg_ain[15] && !prg_write);
assign prg_dout=8'hff;
assign prg_bus_write=0;
assign prg_conflict=0;
assign has_savestate=1;
assign prg_conflict_d0=0;
assign has_flashsaves=0;
assign game148_hint_physical={9'h100,game148_hint_logic[12:0]};
assign vram_ce=chr_ain_orig[13];
assign vram_a10=flags[14] ? chr_ain_orig[10] : chr_ain_orig[11];
assign chr_aout=vram_ce ? {11'h740,vram_a10,chr_ain_orig[9:0]} : {9'h100,chr_ain_orig[12:0]};
assign chr_dout=8'hff;
assign has_chr_dout=0;
assign chr_allow=0;
assign mapper_addr=0;
assign mapper_data_out=0;
assign mapper_prg_write=0;
assign mapper_ovr=0;
assign irq=0;
assign audio=audio_in;
assign diskside=0;
assign Savestate_MAPRAMReadData=0;
endmodule
""")
    edit(b/'rtl/nes.v',("mr_int && (prg_addr[15] || (prg_addr[15:13]==3'd3 && !prg_linaddr[21])) && prg_allow","mr_int && prg_addr[15] && prg_allow"))
    edit(b/'nes_probe.sv',('input wire cart_ppu_ready,','input wire [1:0] nr_config,\ninput wire cart_ppu_ready,'),
        ("64'd69","{48'd0,nr_config,14'd0}"),("21'h01ffff","21'h007fff"),("20'h1ffff","20'h01fff"))
    edit(b/'nes_live_joint.sv',('nes_probe dut(.*);','''wire [1:0] nr_config_raw;
 (* altera_attribute="-name SYNCHRONIZER_IDENTIFICATION FORCED_IF_ASYNCHRONOUS" *) reg [1:0] nr_meta,nr_config;
 always @(posedge clk)begin nr_meta<=nr_config_raw;nr_config<=nr_meta;end
 nes_probe dut(.*);'''),('nes_spi_boot loader_boot(','nes_spi_boot loader_boot(.nr_config(nr_config_raw),'))
    edit(b/'nes_spi_boot.sv',('output wire rom_chr32,','output wire [1:0] nr_config,output wire rom_chr32,'),
        ('control(.check_enable','control(.nr_config(nr_config),.check_enable'),('boot(.check_enable','boot(.short_prg(nr_config[1]),.check_enable'))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'ha6","snapshot<={8'ha7"),
        ('output reg load_begin,','output reg [1:0] nr_config,output reg load_begin,'),
        ('checked_data<=0;load_chr32<=0;', 'checked_data<=0;load_chr32<=0;nr_config<=0;'),
        ('pending_command==0)load_chr32<=pending_arg[0];','pending_command==0)begin load_chr32<=pending_arg[0];nr_config<={pending_arg[2],pending_arg[3]};end'),
        ('(arg!=2 && arg!=3)',"((arg&8'hf2)!=8'h02)"))
    edit(b/'nes_rom_loader.sv',('input wire load_begin,','input wire short_prg,load_begin,'),
        ("total=20'h40000;","total=short_prg ? 20'h06000 : 20'h0a000;\n wire pattern=short_prg ? loaded_bytes[14] : loaded_bytes[15];"),
        ("loaded_bytes[17]?22'h200000+{5'd0,loaded_bytes[16:0]}:{2'd0,loaded_bytes}","pattern ? {9'h100,loaded_bytes[12:0]} : {7'd0,loaded_bytes[14:0]}"),
        ('loaded_bytes[17]?byte_address','pattern?byte_address'))
    edit(b/'nes_rom_boot.sv',('input wire load_begin,','input wire short_prg,load_begin,'),
        ('loader(.check_loaded','loader(.short_prg(short_prg),.check_loaded'),
        ("check_address < 20'h40000","check_address < (short_prg ? 20'h06000 : 20'h0a000)"),
        ("check_address[17] ?\n     (22'h200000 | check_address[16:0]) : {2'b0,check_address}","(short_prg ? check_address[14] : check_address[15]) ?\n     {9'h100,check_address[12:0]} : {7'd0,check_address[14:0]}"),
        ("(raw_check_address[21] ? 20'h20000 : 20'd0) | raw_check_address[16:0]","raw_check_address[21] ? ((short_prg ? 20'h04000 : 20'h08000) | raw_check_address[12:0]) : {5'd0,raw_check_address[14:0]}"))
    edit(b/'nes_source_epoch207.sv',("loaded_bytes!=20'h40000","(loaded_bytes!=20'h06000 && loaded_bytes!=20'h0a000)"))
    edit(b/'nes_rom_service.sv',("25'h20000","25'h08000"),("22'h220000","22'h202000"))
    with (b/'board.sdc').open('a') as sdc:
        for i in range(2):
            path=f" -from [cdc181_exact {{nes_live_joint:core|nes_spi_boot:loader_boot|nes_rom_spi_check:control|nr_config[{i}]}}] -to [cdc181_exact {{nes_live_joint:core|nr_meta[{i}]}}]\n"
            sdc.write("\nset_max_delay 11.904"+path+"set_false_path -hold"+path)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' if(c->format==NES_20 && c->mapper==2 && c->submapper==2'
    edit(s/'nes_cartridge_header.h',(anchor,''' if(!c->mapper && !c->submapper && !c->diskdude && c->wiring<=1 &&
    (c->prg_size==16384 || c->prg_size==32768) && c->chr_size==8192 &&
    !c->work_ram && !c->pattern_ram)return 0xa7;
'''+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"fm1\0";',r'"fm1\0" "nr0\0";'),('index>=43','index>=44'),
         ('nes_cart_battery,nes_trainer;','nes_cart_battery,nes_trainer,nes_nr_vertical;'),
         ('nes_cart_battery=header','nes_nr_vertical=header[6]&1u;\n   nes_cart_battery=header'))
    edit(s/'nes_mmc479.h',('return index<43;', 'return index<44;'),('nes_board_id==0xa6','nes_board_id==0xa7 || nes_board_id==0xa6'),
         ('#define NES_BEGIN_SIZE (','extern uint8_t nes_nr_vertical;\n#define NES_BEGIN_SIZE (nes_board_id==0xa7 ? ((nes_prg_bytes==16384?4u:0u)|(nes_nr_vertical?8u:0u)) : '))
    edit(s/'nes_savefile.c',('return ((nes_board_id==0x9b','return ((nes_board_id==0xa7 && (id.rom_bytes==0x6000u || id.rom_bytes==0xa000u)) || (nes_board_id==0x9b'))
    # One known wrong H/V flag. Unknown payloads always follow the header.
    if mode=='debug':edit(s/'nes_h1_stm32.c',('expected_crc=crc^0xffffffffu;', 'expected_crc=crc^0xffffffffu;\n if(nes_board_id==0xa7 && expected_crc==0xbdf55be5u)nes_nr_vertical=1;'))
    if mode=='release':
        edit(s/'nes_retail_preload1054.inc',(' if(nes_board_id==0x86 && ~crc==',' if(nes_board_id==0xa7 && ~crc==0xbdf55be5u)nes_nr_vertical=1;\n if(nes_board_id==0x86 && ~crc=='))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1124',b'debug1125').replace(b'DEBUG1124',b'DEBUG1125').replace(b'edition=1124',b'edition=1125'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    for name in CARTS:board(name)
    for mode in ('debug','release'):arm(mode)
