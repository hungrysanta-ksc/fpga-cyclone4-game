# SPDX-License-Identifier: MIT
"""Integrate the writable 256 KiB CHR MMC5 mapper with Just Breed's EX attributes."""
from pathlib import Path
from shutil import copyfile,copytree
import sys
from prepare_boards1311 import PROBES,edit

OUT=PROBES/'nes-window1451/jbr'
BASE=PROBES/'nes-window1352/trial03/m5w'
JAPAN=PROBES/'nes-window1448/jbr/jbr'
def patch(p, *pairs):
    text=p.read_bytes().decode('latin1')
    for before,after in pairs:
        if text.count(before)!=1:raise ValueError((p.name,before,text.count(before)))
        text=text.replace(before,after)
    p.write_bytes(text.encode('latin1'))

def board(b):
    copytree(BASE,b,dirs_exist_ok=True)
    # Same ordinary input transport as the 1448 extended-attribute board.
    # Reclaim its geometry compression engine for the Korean board's CHR RAM.
    for file in ('nes_native_spi165.sv','nes_checkpoint_spi.sv','cart_nrom.sv','nes_exrom_voyage1073.sv','rtl/savestates.vhd'):
        copyfile(JAPAN/file,b/file)
    from ram_jbk1451 import build
    copyfile(build(),b/'nes_checkpoint_memory.sv')
    # Compact four ordinary 16-bit map cells into one 2234 record before
    # serializing. An incomplete group is zero-extended at its last cell.
    # The low two address bits give the lane. The serializer shifts in 96
    # zero bits before the next group, even when a short record is emitted.
    patch(b/'nes_native_spi165.sv',
          ('reg terminal;', '''reg terminal;

 wire map_cell=record_data[95:93]==0;
 wire cell_last=record_data[63] || &record_data[65:64];'''),
          ('if(record_data[95:93]==0)fault<=1;', '''if(map_cell)begin
       if(cell_last)begin
         held<={4'h1,record_data[75:66],2'b0,record_data[92:77],
                held[47:0],record_data[15:0]};
         terminal<=0;position<=0;total<=4;encoding<=1;
       end else held[47:0]<={held[31:0],record_data[15:0]};
     end else begin'''),
          ('position<=0;total<=12-width(record_data[95:93]);encoding<=1;',
           'position<=0;total<=12-width(record_data[95:93]);encoding<=1;\n     end'))
    p=b/'board.sdc'
    p.write_bytes(b''.join(l for l in p.read_bytes().splitlines(True) if b'|mw_meta}' not in l))
    patch(b/'board.qsf',('set_global_assignment -name SYSTEMVERILOG_FILE cart_nrom.sv',
       'set_global_assignment -name SYSTEMVERILOG_FILE nes_exrom_voyage1073.sv\nset_global_assignment -name SYSTEMVERILOG_FILE cart_nrom.sv'))
    patch(b/'nes_live_joint.sv',
          ('wire [13:0] bat_addr','wire [14:0] bat_addr'),("{11'hf0,bat_addr}","{10'h78,bat_addr}"),
          ('(* preserve *) reg mw_meta,mw_small;', 'wire state_push; wire [7:0] state_byte;'),
          ('state_port(.mw_small(mw_small),','state_port(.state_push(state_push),.state_byte(state_byte),'),
          ('always @(posedge clk)begin mw_meta<=mw_mem;mw_small<=mw_meta;end',''))
    patch(b/'nes_checkpoint_spi.sv',('WORDS=2785','WORDS=37601'),
          ("{4'd0,stream_addr[12:1]}","stream_addr[16:1]"),
          ('[12:0] bat_addr','[14:0] bat_addr'),("{3'b0,bat_addr}","{1'b0,bat_addr}"),
          ('index<8192','index<32768'),('bat_addr<=index[12:0]','bat_addr<=index[14:0]'))
    patch(b/'nes_rom_spi.sv',("(mw_small ? 8'hb8 : 8'hb9) : 8'hd7","8'hc8 : 8'hca"),
          ("(arg & 8'hfa)!=8'h42","arg[7:1]!=7'h01"))
    patch(b/'nes_probe.sv',('input wire mw_small,','input wire state_push,input wire [7:0] state_byte,'),
          ('.mw_small(mw_small),.prg_mask(','.state_push(state_push),.state_byte(state_byte),.prg_mask('),
          (".ext_audio('0)",".ext_audio(1'b1)"))
    patch(b/'rtl/nes.v',('input mw_small,','input state_push, input [7:0] state_byte,'),
          ('.paused            (freeze_clocks),','.paused            (corepause_active_delay),'),
          ('wire sprite_preview699,sprite_high703;', 'wire mapper_sprite_fetch,sprite_preview699,sprite_high703;'),
          ('.game160_restart_hint(game160_restart_hint),','.mapper_sprite_fetch(mapper_sprite_fetch),.game160_restart_hint(game160_restart_hint),'),
          ('.mw_small(mw_small),.line(scanline_ppu),.dot(ppu_cycle),.render(ppu_ce && |native_display_mask[4:3]),',
           '.restore_bank(Savestate_RAMType==7),.ppu_fetch(ppu_ce),.sprite_window(mapper_sprite_fetch),.tall_sprites(native_pattern_mode[2]),'),
          ('savestates savestates (.mw_small(mw_small),','savestates savestates (.state_push(state_push),.state_byte(state_byte),'))
    patch(b/'rtl/ppu.sv',('output wire game160_restart_hint,','output wire game160_restart_hint, output wire mapper_sprite_fetch,'),
          ('wire sprite_load_en;','wire sprite_load_en;\nassign mapper_sprite_fetch=sprite_load_en;'))
    patch(b/'nes_native_frame201.sv',('.emphasis(emphasis),',".emphasis((&emphasis) ? 3'd0 : emphasis),"),
          ('.display_mask(display_mask),.palette(palette),',".display_mask({(&display_mask[7:5]) ? 3'd0 : display_mask[7:5],display_mask[4:0]}),.palette(palette),"))
    # The same word order as M5W, with four battery banks after 256 KiB CHR.
    p=b/'rtl/savestates.vhd'
    patch(p,('unsigned(11 downto 0) :=','unsigned(15 downto 0) :='),
          ('65,97,98,1122,1378,1634','65,97,225,32993,33249,33505'),
          ('16#3c2000#','16#200000#'),('96,224,1248,1504,1760,2784','96,224,32992,33248,33504,37600'),
          ('000015C200000000','000125C200000000'),('Save_RAMAddr <= std_logic_vector(',
          '''Save_RAMAddr <= "0001000" & std_logic_vector(word_index(14 downto 0)-to_unsigned(225,15)) & std_logic_vector(subaddr(2 downto 0)) when region=2 else
                   "0001111000" & std_logic_vector(word_index(11 downto 0)-to_unsigned(737,12)) & std_logic_vector(subaddr(2 downto 0)) when region=5 else
                   std_logic_vector('''),
          ('word_index(11 downto 2)=to_unsigned(2,10)','word_index(15 downto 2)=to_unsigned(2,14)'),
          ('to_unsigned(last_word(region),12)','to_unsigned(last_word(region),16)'),
          ('savestate_address/8192,13','savestate_address/131072,9'))
    edit(p,('to_unsigned(1,12)','to_unsigned(1,16)',2))
    # PRG-ROM is 1 MiB with two low writable regions. The cartridge uses
    # $5113=0 or 3. Writes through $8000..$BFFF also select bank zero.
    patch(b/'cart_nrom.sv',
          ('wire [63:0] pulses;', 'wire [63:0] pulses; reg [1:0] work_bank;'),
          ('wire work_chip=prg_ain[15] ? prg[15] : low_window_work;',
           '''always @(posedge clk) begin
 if(reset) work_bank<=0;
 else if(restore_bank && paused && SaveStateBus_Adr==32 && Savestate_MAPRAMAddr[2:0]==7)
   work_bank<=Savestate_MAPRAMWriteData[4:3];
 else if(ce && prg_write && prg_ain==16'h5113) work_bank<=prg_din[1:0];
end'''),
          ("{5'd0,half,enables}","{3'd0,work_bank,half,enables}"),
          ("(prg_mask[18] ? {12'h1e0,prg_ain[12:0]} : 25'h3fffff)","{10'h78,(prg_ain[15] ? prg[14:13] : work_bank),prg_ain[12:0]}"),
          ("{6'd0,prg[18]&prg_mask[18],prg[17:0]}","{5'd0,prg}"),
          ("assign chr_allow=1'b0;","assign chr_allow=1'b1;"))
    # The translation copies 32 contiguous 8 KiB pages at power-on via
    # $5101=0/$5127, then uses 1 KiB mode with extended attributes.
    patch(b/'nes_exrom_voyage1073.sv',
          ('wire [2:0] page=lookup[12:10];',"wire [2:0] page=chr_mode[0] ? lookup[12:10] : 3'b111;"),
          ("case(2'd3)","case(chr_mode[0] ? 2'd3 : 2'd0)"))
if __name__=='__main__':
    board(OUT/(sys.argv[1] if len(sys.argv)>1 else 'jbk'))
