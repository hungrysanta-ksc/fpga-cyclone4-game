// PRG mode 3 (8 KiB windows) or mode 1 (16 KiB pairs).
// Eight independently selected 1 KiB CHR RAM pages. No extended attributes.
localparam PAIR=@PAIR@;
reg [6:0] b4,b5,b6,b7;
reg [63:0] pages;
reg [3:0] nt;
reg p1,p2,enabled,pending,wbank;
reg [7:0] compare_line;
wire [44:0] regs={wbank,pending,enabled,compare_line,p2,p1,nt,b7,b6,b5,b4};
// With PPU clocks stopped, checkpoint byte 33 uses the same page port.
wire [2:0] page_index=Savestate_MAPRAMactive ? Savestate_MAPRAMAddr[2:0] : chr_ain_orig[12:10];
wire [7:0] pattern_page=pages[8*page_index+:8];
wire [63:0] packed_regs={19'd0,regs};
assign mapper_byte=SaveStateBus_Adr[0]?pattern_page:packed_regs[8*Savestate_MAPRAMAddr[2:0]+:8];
// $5104 mode 2. This 1 KiB belongs to the CPU, not the PPU.
// The stopped-state walker already reserves words 97..224 for this port.
wire ex_select=prg_ain[15:10]==6'h17;
wire [9:0] ex_addr=Savestate_MAPRAMactive ? Savestate_MAPRAMAddr[9:0] : prg_ain[9:0];
wire ex_we=Savestate_MAPRAMactive ? Savestate_MAPRAMWrEn :
           ce && !reset && !paused && prg_write && ex_select;
(* ramstyle="M9K" *) reg [7:0] exram[0:1023];
reg [7:0] ex_q;
always @(posedge clk)begin
 if(ex_we)exram[ex_addr]<=Savestate_MAPRAMactive ? Savestate_MAPRAMWriteData : prg_din;
 ex_q<=exram[ex_addr];
end
assign Savestate_MAPRAMReadData=ex_q;
wire [6:0] page=PAIR ? {prg_ain[14]?b7[6:1]:b5[6:1],prg_ain[13]} :
                 prg_ain[14] ? (prg_ain[13]?b7:b6) : (prg_ain[13]?b5:b4);
assign work_ram=prg_ain[15:13]==3;
assign ram_writable=p1 && p2;
assign prg={page,prg_ain[12:0]};
assign vram_a10=nt[chr_ain_orig[11:10]];
assign chr={pattern_page,chr_ain_orig[9:0]};
// Sprite preview is fed chr_addr itself. The ROM prefetch port is
// permanently disabled for this SRAM board.
assign prediction=chr;
assign irq=enabled && pending;
assign prg_dout=ex_select ? ex_q : {pending,line<240,6'd0};
always @(posedge clk) begin
 if(reset)begin
  {wbank,pending,enabled,compare_line,p2,p1,nt,b7,b6,b5,b4}<={17'd0,7'h7f,7'h7e,14'd0};
  pages<=0;
 end else if(SaveStateBus_load && SaveStateBus_wren)begin
  if(SaveStateBus_Adr==32)
   {wbank,pending,enabled,compare_line,p2,p1,nt,b7,b6,b5,b4}<=SaveStateBus_Din[44:0];
  if(SaveStateBus_Adr==33)pages<=SaveStateBus_Din;
 end else if(!paused)begin
  if(render && dot==3 && line<240 && line!=0 && line==compare_line)pending<=1;
  if(ce && prg_read && prg_ain==16'h5204)pending<=0;
  if(ce && prg_write)begin
   if(prg_ain[15:3]==13'h0a24)pages[8*prg_ain[2:0]+:8]<=prg_din;
   case(prg_ain)
    16'h5102:p1<=prg_din[1:0]==2;
    16'h5103:p2<=prg_din[1:0]==1;
    16'h5105:nt<={prg_din[6],prg_din[4],prg_din[2],prg_din[0]};
    16'h5113:if(PAIR)wbank<=prg_din[0];
    16'h5114:if(!PAIR)b4<=prg_din[6:0];
    16'h5115:b5<=prg_din[6:0];
    16'h5116:if(!PAIR)b6<=prg_din[6:0];
    16'h5117:b7<=prg_din[6:0];
    16'h5203:compare_line<=prg_din;
    16'h5204:enabled<=prg_din[7];
   endcase
  end
 end
end
