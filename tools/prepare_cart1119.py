"""Mapper 12, two independent 256 KiB CHR extensions on a wide transport."""
from prepare_cart1118 import ROOT,OUT as PRIOR,edit,Path,copytree,crc32
OUT=PRIOR.with_name('nes-cart1119')
CARTS={'m12':(0xa3,17,19,0)}
GAMES={'deja':('m12',0x45bd517b)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes3').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    b=OUT/'m12'
    base=OUT.with_name('nes-cart1106')/'m4lc'
    # Use the wide input and tile protocol with the ordinary MMC3 save walker.
    copytree(OUT.with_name('nes-cart1113')/'ex5s',b,dirs_exist_ok=True,
             ignore=lambda d,files:['nes_exrom_voyage1073.sv'])
    for file in ('cart_nrom.sv','nes_checkpoint_spi.sv','nes_checkpoint_memory.sv',
                 'nes_probe.sv','nes_rom_service.sv','nes_rom_physical.sv','rtl/nes.v','rtl/ppu.sv','rtl/savestates.vhd'):
        (b/file).write_bytes((base/file).read_bytes())
    sdc=(base/'board.sdc').read_text()
    pair=sdc[sdc.index('# The sampled pair'):].split('\n}\n',1)[0]+'\n}\n'
    f=b/'board.sdc'
    f.write_bytes((f.read_text().rstrip()+'\n'+pair).encode())
    edit(b/'board.qsf',('set_global_assignment -name SYSTEMVERILOG_FILE nes_exrom_voyage1073.sv',''))
    edit(b/'nes_rom_spi.sv',("8'h9c,flags","8'ha3,flags"))
    edit(b/'nes_probe.sv',("21'h03ffff","21'h01ffff"),("20'h3ffff","20'h7ffff"))
    edit(b/'rtl/nes.v',("ppumem_addr[21:18]==4'h8","ppumem_addr[21:19]==3'b100"),
         ("prg_addr[15:13]==3'b101)", "prg_addr[15:13]==3'b101 || (prg_addr>=16'h4020 && prg_addr<16'h6000))"))
    edit(b/'cart_nrom.sv',("21'h3ffff","21'h1ffff"),
         ("assign mmc3_alt_behavior = acclaim;", "assign mmc3_alt_behavior = 1'b1; // MMC3 revision A"),
         ("assign game148_hint_physical=22'h200000 | (game148_chr_offset & 22'h03ffff);","""// Mapper 12 selects the extension by PPU A12, independently of MMC3 inversion.
reg [1:0] upper;
wire extension_port=prg_ain>=16'h4020 && prg_ain<16'h6000;
wire [1:0] next_upper={prg_din[4],prg_din[0]};
always @(posedge clk)
 if(reset)upper<=0;
 else if(SaveStateBus_load)begin
   if(SaveStateBus_wren && !SaveStateBus_rst && SaveStateBus_Adr==34)upper<=SaveStateBus_Din[1:0];
 end else if(ce && prg_write && extension_port)upper<=next_upper;
wire [1:0] hint_upper=game158_preview_write && extension_port ? next_upper : upper;
assign game148_hint_physical={3'b100,hint_upper[game148_hint_logic[12]],game148_chr_offset[17:0]};"""),
         ("(22'h200000 | (mc & 22'h03ffff))","{3'b100,upper[chr_ain_orig[12]],mc[17:0]}"),
         ('assign SaveStateBus_Dout = ignored_state;',"""assign SaveStateBus_Dout = SaveStateBus_Adr==34 && Savestate_MAPRAMAddr[2:0]==0 ?
    {62'd0,upper} : ignored_state;"""))
    edit(b/'nes_live_joint.sv',('wire state_push; wire [7:0] state_byte;',''),
         ('.state_push(state_push),.state_byte(state_byte),',''),
         ('nes_rom_early rom_service(', 'nes_rom_early rom_service(.chr_plane1(bg_word),'),
         ('.rom_ready(rom_ready),.rom_request(rom_request)', '.rom_ready(rom_ready && !state_sleep),.rom_request(rom_request)'),
         ('.DEVICE_CHR(1)', '.CHR_RAM(0)'))
    edit(b/'nes_rom_service.sv',("25'h40000","25'h20000"),("22'h240000","22'h280000"),
         ("{1'b0,(use_prefetch ? hint_address[17:0] : row_address[17:0])}","(use_prefetch ? hint_address[17:0] : row_address[17:0])"),
         ("[17:0]","[18:0]"))
    # PRG is one 128 KiB page. The next four pages are CHR, numbered 0..3.
    edit(b/'nes_rom_loader.sv',("22'h060000","22'h0a0000"),("13'h05ff","13'h09ff"),
         ("pattern=loaded_bytes[18];","pattern=|loaded_bytes[19:17];"),
         ("{pattern,3'b000,loaded_bytes[17:0]}","{pattern,2'b00,pattern ? loaded_bytes[18:17]-2'd1 : 2'd0,loaded_bytes[16:0]}"))
    edit(b/'nes_rom_boot.sv',("22'h060000","22'h0a0000"),
         ("pattern=check_address[18];","pattern=|check_address[19:17];"),
         ("{pattern,3'b000,check_address[17:0]}","{pattern,2'b00,pattern ? check_address[18:17]-2'd1 : 2'd0,check_address[16:0]}"),
         ("{raw_check_address[20:18],raw_check_address[21],raw_check_address[17:0]}",
          "{raw_check_address[20:19],{1'b0,raw_check_address[18:17]}+raw_check_address[21],raw_check_address[16:0]}"))
    edit(b/'nes_source_epoch207.sv',("22'h060000","22'h0a0000"))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' /* Legacy unspecified conflicts'
    edit(s/'nes_cartridge_header.h',(anchor,""" if(c->mapper==12 && !c->submapper && c->wiring==2 && !c->pattern_ram &&
    !c->diskdude && c->prg_size==131072 && c->chr_size==524288 &&
    (c->format==NES_INES ? c->work_ram<=1 : c->work_ram==0x70))return 0xa3;
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"vrc4d\0";',r'"vrc4d\0" "m12\0";'),('index>=39','index>=40'))
    edit(s/'nes_mmc479.h',('return index<39;', 'return index<40;'))
    edit(s/'nes_planner211.c',('nes_board_id!=0x98 &&','nes_board_id!=0x98 && nes_board_id!=0xa3 &&'))
    edit(s/'nes_native165.c',('nes_board_id==0x9c;', 'nes_board_id==0x9c || nes_board_id==0xa3;'))
    edit(s/'nes_savefile.c',('nes_board_id==0xa0 || nes_board_id==0x87','nes_board_id==0xa3 || nes_board_id==0xa0 || nes_board_id==0x87'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_text(f.read_text().replace('debug1118','debug1119'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
