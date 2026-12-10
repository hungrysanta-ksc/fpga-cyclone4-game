"""Legacy MMC5 ELROM, no PRG RAM. Preserve the wide transport and IRQ walker."""
from pathlib import Path
from shutil import copytree
from zlib import crc32
from prepare_cart1112 import OUT as PRIOR,ROOT,edit

OUT=PRIOR.with_name('nes-cart1113')
CARTS={'ex5s':(0x9c,18,17,0)}
GAMES={'castle':('ex5s',0x7cc9c669)}
BOARD=OUT/'ex5s'

def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes2').glob('*.nes')
                if crc32(f.read_bytes())==GAMES[key][1])

ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    copytree(PRIOR/'ex5w',BOARD,dirs_exist_ok=True)
    edit(BOARD/'nes_rom_spi.sv',("8'h90,flags","8'h9c,flags"),("(arg&8'hfa)!=2","(arg&8'hfe)!=2"))
    edit(BOARD/'nes_rom_loader.sv',
         ("short_prg ? 22'h180000 : 22'h200000","22'h060000"),
         ("loaded_bytes[20] || (chr32 && loaded_bytes[19])","loaded_bytes[18]"),
         ("{pattern,1'b0,loaded_bytes[19]^(chr32 && pattern),loaded_bytes[18:0]}","{pattern,3'b000,loaded_bytes[17:0]}"),
         ("(chr32?13'h17ff:13'h1fff)","13'h05ff"))
    edit(BOARD/'nes_rom_boot.sv',
         ("!check_address[21] && !(rom_chr32 && (&check_address[20:19]))","check_address<22'h060000"),
         ("check_address[20] || (rom_chr32 && check_address[19])","check_address[18]"),
         ("{pattern,1'b0,check_address[19]^(rom_chr32 && pattern),check_address[18:0]}","{pattern,3'b000,check_address[17:0]}"),
         ("{raw_check_address[20] || (rom_chr32 && !raw_check_address[21] && raw_check_address[19]),raw_check_address[21] && (!rom_chr32 || raw_check_address[19]),raw_check_address[19]^(rom_chr32 && raw_check_address[21]),raw_check_address[18:0]}",
          "{raw_check_address[20:18],raw_check_address[21],raw_check_address[17:0]}"),
         (' assign check_ready=check_active && raw_check_ready;', ''' // Separate the range comparator from the physical reader's address enable.
 // A pending request owns the reader until launch. Loss of ownership cancels it.
 reg checked_launch;
 reg [21:0] checked_pins;
 always @(posedge mem_clk or posedge reset)
   if(reset) checked_launch<=0;
   else checked_launch<=check_request && check_ready && address_valid;
 always @(posedge mem_clk)
   if(check_request)checked_pins<=layout(physical_check_address);
 assign check_ready=check_active && raw_check_ready && !checked_launch;'''),
         ('!raw_check_ready || !address_valid','!raw_check_ready || checked_launch || !address_valid'),
         ('.check_request(check_request && address_valid && !check_failed)', '.check_request(checked_launch && check_active)'),
         ('.check_address(layout(physical_check_address))','.check_address(checked_pins)'))
    edit(BOARD/'nes_source_epoch207.sv',("(short_prg?22'h180000:22'h200000)","22'h060000"))
    edit(BOARD/'nes_live_joint.sv',
         ("{cpumem_addr[24:20],cpumem_addr[19] && !prg_half[1],cpumem_addr[18:0]}","cpumem_addr"),
         (' (* async_reg="true", preserve *) reg [1:0] prg_half;\n always @(posedge clk) prg_half<={prg_half[0],chr_32k};',''))
    sdc=BOARD/'board.sdc'
    text,tail=sdc.read_text().split('set src1096 ')
    assert len(tail.strip().splitlines())==4 and 'prg_half[0]' in tail
    sdc.write_text(text.rstrip()+'\n',newline='\n')
    # The second ExRAM port serves nametable/fill fetches. Keep the CPU
    # and paused-state port independent, including during cold restore.
    edit(BOARD/'nes_exrom_voyage1073.sv',
         ('input wire ppu_fetch, sprite_window, tall_sprites,','''input wire ppu_fetch, sprite_window, tall_sprites,
 input wire nt_ex, ppu_store, input wire [7:0] ppu_data,
 output wire [7:0] nt_data,'''),
         ('   metadata <= exram[tile_cell];',''' end
 wire [9:0] nt_address=nt_ex ? ppu[9:0] : tile_cell;
 always @(posedge clk) begin
   if(!reset && !state_active && nt_ex && !ex_mode[1] && ppu_store)
     exram[nt_address] <= ppu_data;
   metadata <= exram[nt_address];'''),
         (' assign state_q=cpu_exram;'," assign nt_data=ex_mode[1] ? 8'd0 : metadata;\n assign state_q=cpu_exram;"))
    edit(BOARD/'cart_nrom.sv',
         ('wire [7:0] mapper_byte;', '''wire [7:0] mapper_byte;
wire [1:0] source;
wire [7:0] fill_tile,ex_tile,attr;
wire [1:0] fill_color;
wire attr_sel;
wire nt=chr_ain_orig[13];
wire ex=nt && source==2;
wire [7:0] fill=&chr_ain_orig[9:6] ? {4{fill_color}} : fill_tile;
assign has_chr_dout=attr_sel || (nt && source[1]);
assign chr_dout=attr_sel ? attr : source[0] ? fill : ex_tile;'''),
         ('.attr_override(has_chr_dout),.attr_data(chr_dout),','''.nt_ex(ex),.ppu_store(ppu_fetch && chr_write),.ppu_data(chr_din),.nt_data(ex_tile),
 .attr_override(attr_sel),.attr_data(attr),'''),
         ('.nt_page(vram_a10),','.source(source),.fill_tile(fill_tile),.fill_color(fill_color),'),
         ('output wire nt_page,','output wire [1:0] source, output reg [7:0] fill_tile, output reg [1:0] fill_color,'),
         ("{16'd0,bank7","{6'd0,fill_color,fill_tile,bank7"),
         ("assign nt_page=nt_map[{ppu[11:10],1'b0}];","assign source=nt_map[{ppu[11:10],1'b0}+:2];"),
         ('nt_map<=0;', 'fill_color<=0;fill_tile<=0;nt_map<=0;'),
         ('     if((state_write && state_lane==1)',"""     if((state_write && state_lane==6) || (ce && wr && cpu==16'h5106))fill_tile<=reg_data;
     if((state_write && state_lane==7) || (ce && wr && cpu==16'h5107))fill_color<=reg_data[1:0];
     if((state_write && state_lane==1)"""),
         ("work_ram ? ({11'h0f0,1'b0,prg_ain[12:0]}) :","work_ram ? 25'h3fffff :"),
         ("{5'd0,prg}","{7'd0,prg[17:0]}"),
         ("(work_ram && (!prg_write || ram_writable)) || ",""),
         ("assign vram_ce=chr_ain_orig[13];","assign vram_a10=source[0];\nassign vram_ce=nt && !source[1];"),
         ("assign chr_aout=vram_ce ?","assign chr_aout=nt ?"),
         ("22'h200000 | chr)","22'h200000 | chr[16:0])"),
         ("22'h200000 | prediction)","22'h200000 | prediction[16:0])"))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    anchor=' if(c->format==NES_INES && !c->diskdude && c->mapper==5'
    edit(src/'nes_cartridge_header.h',(anchor,""" if(c->format==NES_INES && !c->diskdude && c->mapper==5 && !c->wiring &&
    c->prg_size==262144 && c->chr_size==131072 && !c->work_ram)return 0x9c;
"""+anchor))
    edit(src/'nes_mmc479.h',('nes_board_id==0x9b ||','nes_board_id==0x9b || nes_board_id==0x9c ||'),
         ('return index<32;', 'return index<33;'))
    edit(src/'nes_menu_diagnostic.c',(r'"cn128\0";',r'"cn128\0" "ex5s\0";'),('index>=32','index>=33'))
    edit(src/'nes_savefile.c',('return bytes>=0x100000u ?', 'return (nes_board_id==0x9c || bytes>=0x100000u) ?'))
    edit(src/'nes_native165.c',('bool wide=nes_board_id==0x90;', 'bool wide=nes_board_id==0x90 || nes_board_id==0x9c;'))
    edit(src/'nes_planner211.c',('nes_board_id!=0x90 &&','nes_board_id!=0x90 && nes_board_id!=0x9c &&'))
    if mode=='debug':
        edit(src/'nes_runtime_board165.inc',('nes_board_id==0x90?18000','(nes_board_id==0x90 || nes_board_id==0x9c)?18000'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=src/name
        f.write_text(f.read_text().replace('debug1112','debug1113'))
    for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
