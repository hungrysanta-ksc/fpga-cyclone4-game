"""NES2 MMC5 256K PRG, 8K volatile work RAM, eight 8K CHR RAM banks."""
from play_cart1153 import OUT,PRIOR,Path
from prepare_cart1129 import copytree,edit
HERE=Path(__file__).parent

def board():
    b=OUT/'m5d'
    copytree(PRIOR/'m5s',b,dirs_exist_ok=True)
    for name in ('nes_rom_loader','nes_rom_boot','nes_source_epoch207','nes_rom_service'):
        f=b/(name+'.sv')
        edit(f,("h080000","h040000"))
    edit(b/'nes_rom_loader.sv',("12'h7ff","12'h3ff"))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'hb5","snapshot<={8'hb6"))
    edit(b/'nes_probe.sv',("21'h07ffff","21'h03ffff"))
    f=b/'cdc576.sdc'
    f.write_bytes(b''.join(l for l in f.read_bytes().splitlines(keepends=True) if not (b'|address_hold[18]' in l and b'|check_response_address[18]' in l)))
    edit(b/'nes_checkpoint_spi.sv',('WORDS=2785','WORDS=9953'),("{4'd0,stream_addr[12:1]}","{2'd0,stream_addr[14:1]}"))
    edit(b/'rtl/savestates.vhd',('word_index : unsigned(11','word_index : unsigned(13'),
         ('1248,1504,1760,2784','8416,8672,8928,9952'),('000015C2','00004DC2'),
         ('Save_RAMAddr <= std_logic_vector','''Save_RAMAddr <= "000100000" & std_logic_vector(word_index(12 downto 0)-to_unsigned(225,13)) & std_logic_vector(subaddr(2 downto 0)) when region=2 else
                   std_logic_vector'''),
         ('word_index(11 downto 2)=to_unsigned(2,10)','word_index(13 downto 2)=to_unsigned(2,12)'),
         ('last_word(region),12','last_word(region),14'),('savestate_address/8192,13','savestate_address/32768,11'),
         ('word_index <= to_unsigned(1,12)','word_index <= to_unsigned(1,14)'))
    edit(b/'rtl/nes.v',('cart_top multi_mapper (','''cart_top multi_mapper (.line(scanline_ppu),.dot(ppu_cycle),.render(ppu_ce && |native_display_mask[4:3]),'''))
    f=b/'cart_nrom.sv'
    s=f.read_text()
    s=s[s.index('module cart_top'):s.index('nes_exrom1056 cartridge')].replace('module cart_top(','''module cart_top(input [8:0] line,dot,input render,''')+"""
// 8 KiB PRG mode 3, CHR mode 0, 8x8 sprites. No cartridge ExRAM.
reg [5:0] b4,b5,b6;
reg [4:0] b7;
reg [2:0] pattern;
reg [3:0] nt;
reg p1,p2,enabled,pending;
reg [7:0] compare_line;
wire [41:0] regs={pending,enabled,compare_line,p2,p1,nt,pattern,b7,b6,b5,b4};
wire [63:0] packed_regs={22'd0,regs};
assign mapper_byte=packed_regs[8*Savestate_MAPRAMAddr[2:0]+:8];
assign Savestate_MAPRAMReadData=0;
wire [5:0] page=prg_ain[14] ? (prg_ain[13]?{1'b1,b7}:b6) : (prg_ain[13]?b5:b4);
assign work_ram=prg_ain[15:13]==3 || (prg_ain[15] && !page[5]);
assign ram_writable=p1 && p2;
assign prg={2'b0,page[4:0],prg_ain[12:0]};
assign vram_a10=nt[chr_ain_orig[11:10]];
assign chr={2'd0,pattern,chr_ain_orig[12:0]};
assign prediction={2'd0,pattern,game148_hint_logic[12:0]};
assign irq=enabled && pending;
assign prg_dout={pending,line<240,6'd0};
always @(posedge clk) begin
 if(reset)begin
  {pending,enabled,compare_line,p2,p1,nt,pattern,b7,b6,b5,b4}<={19'd0,5'd31,18'd0};
 end else if(SaveStateBus_load && SaveStateBus_wren && SaveStateBus_Adr==32)
  {pending,enabled,compare_line,p2,p1,nt,pattern,b7,b6,b5,b4}<=SaveStateBus_Din[41:0];
 else if(!paused)begin
  if(render && dot==3 && line<240 && line!=0 && line==compare_line)pending<=1;
  if(ce && prg_read && prg_ain==16'h5204)pending<=0;
  if(ce && prg_write)case(prg_ain)
   16'h5102:p1<=prg_din[1:0]==2;
   16'h5103:p2<=prg_din[1:0]==1;
   16'h5105:nt<={prg_din[6],prg_din[4],prg_din[2],prg_din[0]};
   16'h5114:b4<={prg_din[7],prg_din[4:0]};
   16'h5115:b5<={prg_din[7],prg_din[4:0]};
   16'h5116:b6<={prg_din[7],prg_din[4:0]};
   16'h5117:b7<=prg_din[4:0];
   16'h5127:pattern<=prg_din[2:0];
   16'h5203:compare_line<=prg_din;
   16'h5204:enabled<=prg_din[7];
  endcase
 end
end
"""+s[s.index('assign prg_aout'):s.index('endmodule')+9].replace("prg_ain[15:10]==6'h17 || ","")
    f.write_text(s+'\n')
    f=b/'nes_checkpoint_memory.sv'
    s=f.read_text().replace(' input wire clk, reset, paused,',''' input wire clk, reset, paused, ppumem_read, render,
 output wire [18:0] ram_addr, output wire oe_n,we_n,drive_data,
 input wire [7:0] ram_q, output wire [7:0] write_data,
 input wire held, output wire stable, invalid,
''')
    s=s.replace("state_address[24:13]==12'h100","state_address[24:16]==9'h20").replace("ppumem_addr[21:13]==9'h100","ppumem_addr[21:16]==6'h20")
    s=s.replace('reg [12:0] scrub;', 'reg [17:0] boot;\n wire [12:0] scrub=boot[12:0];').replace('scrub<=0','boot<=0').replace('&scrub','&boot').replace("scrub<=scrub+","boot<=boot+")
    s=s[:s.index('   end else if(i==CHR && CHR_RAM')]+"""   end else if(i==CHR) begin: pattern
     nes_pattern64 patterns(.clk(clk),.reset(reset),.clear_mem(clear_mem),.boot(boot),
       .live(!paused && live_sel[CHR]),.rd(ppumem_read),.wr(ppumem_write),.render(render),
       .addr(ppumem_addr[15:0]),.value(ppumem_dout),.service(service),.restore(state_write),
       .offset(state_address[15:0]),.payload(state_wdata),.q(q[i]),
       .ram_addr(ram_addr),.oe_n(oe_n),.we_n(we_n),.drive_data(drive_data),.ram_q(ram_q),.write_data(write_data),
       .held(held),.stable(stable),.invalid(invalid),.read_addr(chr_scan_address),.data(chr_scan_data));
     assign chr_changed=0;
   end else begin
     nes_local_memory_ram #(.AW(WIDTH)) ram(clk,wr,addr,value,q[i]);
"""+s[s.index('   end\n end endgenerate'):]
    f.write_text(s+(HERE/'pattern1153.sv').read_text())
    (b/'nes_chr_snapshot.sv').write_text((HERE/'snapshot1153.sv').read_text())
    f=b/'nes_live_joint.sv'
    s=f.read_text().replace("ppumem_addr[21:13]==9'h100","ppumem_addr[21:16]==6'h20")
    s=s.replace('wire [12:0] scan_addr;',"""wire held,stable,invalid;
 wire [12:0] scan_addr;""")
    a=s.index('.ram_addr(RAM_ADDR)')
    pins=s[a:s.index(');',a)]
    s=s[:a]+'.held(held),.stable(stable),.invalid(invalid)'+s[s.index(');',a):]
    s=s.replace(' local_memory(',''' local_memory(.held(held),.stable(stable),.invalid(invalid),
 .ppumem_read(ppumem_read),.render(tap_ce && scanline<240 && |native_display_mask[4:3]),
 '''+pins+',\n ')
    s=s.replace('.physical_address(ppumem_addr)',".physical_address({ppumem_addr[21:16],3'd0,ppumem_addr[12:0]})")
    f.write_text(s)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' if(c->format==NES_20 && c->mapper==5 && !c->submapper && c->wiring==2 &&'
    edit(s/'nes_cartridge_header.h',(anchor,""" if(c->format==NES_20 && c->mapper==5 && !c->submapper && c->wiring==1 &&
    c->prg_size==262144 && !c->chr_size && c->work_ram==7 && c->pattern_ram==10)return 0xb6;
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"m5s\0";',r'"m5s\0" "m5d\0";'),('index>=58','index>=59'))
    edit(s/'nes_mmc479.h',('return index<58;', 'return index<59;'),('return index==57','return index==58 || index==57'),
         ('return nes_board_id==0xb4','return nes_board_id==0xb6 || nes_board_id==0xb4'))
    edit(s/'nes_checkpoint_gpio.inc',('if((nes_board_id==0x91','if((nes_board_id==0xb6 || nes_board_id==0x91'))
    edit(s/'nes_savefile.c',('return (nes_board_id==0xb5','if(nes_board_id==0xb6)return 79624u;\n    return (nes_board_id==0xb5'))
    for f in s.glob('nes_*.c'):
        f.write_bytes(f.read_bytes().replace(b'debug1152',b'debug1153').replace(b'DEBUG1152',b'DEBUG1153').replace(b'edition=1152',b'edition=1153'))
        f.touch()
if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
