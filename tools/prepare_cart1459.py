# SPDX-License-Identifier: MIT
"""Prepare new candidates only from the retained and checked 1458 inputs."""
from shutil import copytree
from pathlib import Path
import sys
from prepare_boards1311 import edit,PROBES

BASE=PROBES/'nes-window1458'
OUT=PROBES/'nes-window1459'
ARM=OUT/'trial'
IMAGES=BASE/'images'


def mother():
    b=OUT/'191/prefix'
    copytree(IMAGES/'191/fit2/inputs',b)
    # For all valid verification offsets (0..9ffff), bit 19 alone
    # selects CHR. Avoid decoding bit 18 twice on the 168 MHz path.
    edit(b/'nes_rom_boot.sv',('layout(physical_check_address)',"""
    {physical_check_address[21:4],check_address[19] ?
       {check_address[2:0],check_address[3]} : check_address[3:0]}"""))
    edit(b/'nes_rom_spi.sv',('check_response_address[18:9]==check_request_tag[18:9]',
         'check_response_address[19:9]==check_request_tag[19:9]'))
    # Advance CRC on each of the first 48 SPI bits. Keep validation
    # flags for bytes 5..7 instead of retaining three full bytes.
    spi=b/'nes_rom_spi.sv'
    text=spi.read_text()
    spi.write_bytes(text.encode())
    edit(spi,(text[text.index(' function automatic [7:0] crc_byte'):text.index(' wire [7:0] incoming=')],''),
         ('arg,arg_not,received_crc,tail,crc;', 'arg,crc; reg inverse_ok,crc_ok,tail_ok;'),
         ("crc==received_crc &&\n  tail==8'ha5 && arg_not==~arg", 'crc_ok && tail_ok && inverse_ok'),
         ("arg_not<=0;\n   received_crc<=0;tail<=0;",'inverse_ok<=0;crc_ok<=0;tail_ok<=0;'),
         ("crc!=received_crc || tail!=8'ha5 || arg_not!=~arg",'!crc_ok || !tail_ok || !inverse_ok'),
         ("     if(byte_count<6)crc<=crc_byte(crc,incoming);",''),
         ("    shift<=incoming;bit_count", "    if(byte_count<6)crc<={crc[6:0],1'b0} ^ ((crc[7]^mosi_sync[1]) ? 8'h07 : 8'h00);\n    shift<=incoming;bit_count"),
         ('5:arg_not<=incoming;6:received_crc<=incoming;7:tail<=incoming;',
          "5:inverse_ok<=incoming==~arg;6:crc_ok<=incoming==crc;7:tail_ok<=incoming==8'ha5;"))
    # Decode the common prefix one edge before the status snapshot.
    edit(spi,(' reg arg_write;', ''' reg arg_write,reply_prefix;
 always @(posedge mem_clk or posedge reset)
  if(reset)reply_prefix<=0;
  else if(ss_sync[1])reply_prefix<=0;
  else if(sck_sync[1] && !sck_previous && bit_count==6)
    reply_prefix<={shift[5:0],mosi_sync[1]}==7'h35;'''),
         ("if(incoming==8'h6a)snapshot", "if(reply_prefix && !mosi_sync[1])snapshot"))
    # Decode the registered one-hot phase, avoiding a second copy of
    # the full transition logic driving parallel reject registers.
    loader=b/'nes_rom_loader.sv'
    txt=loader.read_bytes().decode()
    edit(loader,(txt[txt.index(' (* preserve, dont_merge *) reg [1:0] reject_state;'):
                     txt.index(' (* preserve, dont_merge *) reg reject_data_state;')+len(' (* preserve, dont_merge *) reg reject_data_state;')],
         ''' wire deny_begin=phase[RECEIVE] || phase[RUN] || phase[SETUP] || phase[WRITE] || phase[HOLD] || phase[RELEASE];
 wire [1:0] reject_state={phase[IDLE] || deny_begin,deny_begin};
 wire reject_data_state=phase[IDLE] || phase[READY] || phase[RUN];'''),
         (txt[txt.index(' // State-only legality'):txt.index(' wire count_stop=')],''))
    ref=(IMAGES/'m36/board/rtl/nes.v').read_text()
    hold=ref[ref.index('module nes_sprite_wait1069'):]
    decl='output wire rom_cpu_address_valid,rom_ppu_address_valid,game147_prefetch_hint,'
    for path in (b/'rtl/nes.v',b/'nes_probe.sv'):
        edit(path,(decl,'input wire cart_ppu_ready,\n'+decl))
    edit(b/'nes_probe.sv',('.rom_cpu_address_valid(rom_cpu_address_valid),',
         '.cart_ppu_ready(cart_ppu_ready),.rom_cpu_address_valid(rom_cpu_address_valid),'))
    edit(b/'nes_live_joint.sv',(' nes_probe dut(.*);',
         ' wire cart_ppu_ready=rom_ppu_valid;\n nes_probe dut(.*);'))
    core=b/'rtl/nes.v'
    gate="""wire sprite_wait;
// Cover all physical CHR ROM reads, including CPU-driven PPU reads.
// Mapper 191 has RAM at 220000 and nametables above it.
wire wait_eligible=!reset_noSS && !corepause_active && !cpu_ce && !cart_ce &&
   div_ppu==3 && ppumem_read && ppumem_addr[21:17]==5'h10;
nes_sprite_wait1069 wait_rom(.clk(clk),.reset(reset_noSS),.eligible(wait_eligible),
 .response_valid(cart_ppu_ready),.hold(sprite_wait));
"""
    edit(core,('assign refresh    =',gate+'assign refresh    ='),
         ("if (~freeze_clocks | ~(div_ppu == (div_ppu_n - 1'b1))) begin",
          "if (!sprite_wait && (~freeze_clocks | ~(div_ppu == (div_ppu_n - 1'b1)))) begin"),
         ("div_sys <= div_sys +","if(!sprite_wait)div_sys <= div_sys +"),
         ('if (!cpu_ce) begin','if (!cpu_ce && !sprite_wait) begin'))
    with core.open('ab') as f:f.write(('\n'+hold).encode())


def v4c():
    # VRC2U only carries 17 CHR address bits downstream. X5U already
    # supports 512+512 KiB at the loader, reader, capture and tile ports.
    b=OUT/'v4c/parallel'
    copytree(IMAGES/'x5u/board',b)
    # Parallel one-owner terms for the status synchronizer only.
    # Keep the physical SNES transceiver enable and direction unchanged.
    edit(b/'fxpak_nes_screen137_top.sv',(' nes_screen_status151 screen_status(','''
 (* keep *) wire status_cpu_drive=sink_oe204 && !bus_oe_n && bus_dir;
 (* keep *) wire status_dma_drive=!sink_oe204 && bus_oe_n && sink_dir204;
 nes_screen_status151 screen_status('''),
         ('.bus_drive(consumer_dir&&!consumer_oe)', '.bus_drive(!core_reset && (status_cpu_drive || status_dma_drive))'))
    cart=b/'cart_nrom.sv'
    cart.write_bytes((IMAGES/'v2u/board/cart_nrom.sv').read_bytes())
    edit(cart,
        ('[17:0] chr,','[18:0] chr,',2),
        ('reg [7:0] patterns','reg [8:0] patterns'),
        ('wire a0=cpu[1] | (!vrc2 && cpu[6]), a1=vrc2 ? cpu[0] : cpu[2]|cpu[7];',
         'wire a0=cpu[6], a1=cpu[7];'),
        ('wire [7:0] shared_pattern','wire [8:0] shared_pattern'),
        ('wire [7:0] next_pattern=a0 ? {vrc2 && data[3],data[2:0]', 'wire [8:0] next_pattern=a0 ? {data[4:0]'),
        ('shared_pattern[7:4]','shared_pattern[8:4]'),
        ('wire [7:0] predicted','wire [8:0] predicted'),
        ('wire [63:0] vrc_control={22\'d0,pending',"""wire [7:0] upper;
   genvar j;
   for(j=0;j<8;j=j+1) begin: save_top assign upper[j]=patterns[j][8]; end
   wire [63:0] vrc_control={14'd0,upper,pending"""),
        (' : shared_pattern;', ' : shared_pattern[7:0];'),
        ('<=state_word[41:0];',"""<=state_word[41:0];
       for(i=0;i<8;i=i+1)patterns[i][8]<=state_word[42+i];"""),
        ('patterns[i]<={vrc2 && state_word[8*i+7],state_word[8*i +: 7]};',
         'patterns[i][7:0]<=state_word[8*i +: 8];'),
        ("assign prg={2'd0,!vrc2 && bank[4],bank[3:0],cpu[12:0]};",
         """// Last two banks are fixed relative to the actual end of PRG.
   wire fixed=cpu[14:13]==3 || (cpu[14:13]!=1 && (cpu[14]^swap));
   assign prg={1'b0,fixed,bank,cpu[12:0]};"""),
        ("1'b0,vrc2 ? patterns[ppu[12:10]][7:1] : patterns[ppu[12:10]][6:0]","patterns[ppu[12:10]]"),
        ("1'b0,vrc2 ? predicted[7:1] : predicted[6:0]","predicted"))
    edit(b/'rtl/nes.v',('cart_top multi_mapper (.restore_bank(Savestate_RAMType==7),.ppu_fetch(ppu_ce),\n .sprite_window(mapper_sprite_fetch),.tall_sprites(native_pattern_mode[2]),','cart_top multi_mapper ('),
        ("prg_addr==16'h5105","(prg_addr[15:12]==9 || (prg_addr[15:12]>=11 && prg_addr[15:12]<=14))"),
        ('(cart_ppu_ready && !exram_turn)','cart_ppu_ready'))
    edit(b/'nes_probe.sv',(".mapper_flags(64'h0005)",".mapper_flags(64'h0015)"))
    edit(b/'nes_rom_spi.sv',("(mz_ext ? 8'h90 : mz_small ? 8'h9c : 8'hb7) : 8'hdc","8'hc9 : 8'hec"),
         ("(arg & 8'hba)!=8'h02","arg[7:1]!=7'h21"))


def arm(mode):
    link=ARM/mode/'link'
    copytree(BASE/'repeat'/mode/'link',link)
    s=link/'src'
    if mode=='debug':
        for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(s/name,('1458','1459',n))
    anchor=' if(c->format==NES_20 && !c->submapper) {\n  static const struct exact_cart'
    edit(s/'nes_cartridge_header.h',(anchor,""" if(c->format==NES_20 && c->mapper==21 && c->submapper==2 && c->wiring==2 &&
    c->prg_size==524288 && c->chr_size==524288 && c->work_ram==0x70 && !c->pattern_ram)return 0xc9;
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'jbk\000";',r'jbk\000v4c\000";'),
         ('path_offset[77]','path_offset[78]'),('173,177};','173,177,181};'))
    edit(s/'nes_mmc479.h',('return index<77;', 'return index<78;'),
         ('config[73]={','config[78]={\n  [0xc9-0x7c]=64,'))
    edit(s/'nes_h1_stm32.c',('1,0,4,4};','1,0,4,4,0};'))
    edit(s/'nes_run136.inc',('0xc7,0xca };','0xc7,0xca,0xec };'))
    edit(s/'nes_native165.c',('bool wide=nes_board_id==0xc6','bool wide=nes_board_id==0xc9 || nes_board_id==0xc6'))
    edit(s/'nes_resident211.h',('nes_board_id==0xb7 ||','nes_board_id==0xc9 || nes_board_id==0xb7 ||'))
    edit(s/'nes_planner211.c',('0x7c)<77u','0x7c)<78u'),
         ('nes_board_id!=0xb7 &&','nes_board_id!=0xb7 && nes_board_id!=0xc9 &&'))
    for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    if '191' in sys.argv:mother()
    if 'v4c' in sys.argv:v4c()
    if 'arm' in sys.argv:
        for mode in ('debug','release'):arm(mode)
