// Taito TC0190 / TC0690, 128 KiB PRG and CHR, no external WRAM.
// The mode and initial CIRAM layout are stable from validated BEGIN until STOP.
wire tc48=flags[15];
reg horizontal;
reg [3:0] p0,p1;
reg [5:0] c0,c1;
reg [6:0] c2,c3,c4,c5;
reg [7:0] latch,count;
reg [4:0] delay_count;
reg enabled,reload,pending,last_a12;
reg [1:0] cooldown;
wire [4:0] sel={prg_ain[15:13] & {1'b1,tc48,1'b1},prg_ain[1:0]};
wire [7:0] next_count=(reload || count==0) ? latch : count-8'd1;
wire [63:0] banks={15'b0,horizontal,c5,c4,c3,c2,c1,c0,p1,p0};
wire [63:0] timer={37'b0,cooldown,last_a12,pending,enabled,reload,delay_count,count,latch};
wire [63:0] word_out=SaveStateBus_Adr==32 ? banks : SaveStateBus_Adr==33 ? timer : 64'd0;
assign SaveStateBus_Dout=reset ? 64'd0 : {56'd0,word_out[8*Savestate_MAPRAMAddr[2:0]+:8]};
always @(posedge clk)begin
 if(reset)begin
  p0<=0;p1<=1;c0<=0;c1<=1;c2<=4;c3<=5;c4<=6;c5<=7;
  horizontal<=!flags[14];
  {cooldown,last_a12,pending,enabled,reload,delay_count,count,latch}<=0;
 end else if(SaveStateBus_load)begin
  if(SaveStateBus_wren && !SaveStateBus_rst)case(SaveStateBus_Adr)
   32:{horizontal,c5,c4,c3,c2,c1,c0,p1,p0}<=SaveStateBus_Din[48:0];
   33:{cooldown,last_a12,pending,enabled,reload,delay_count,count,latch}<=SaveStateBus_Din[26:0];
   default:;
  endcase
 end else if(!paused)begin
  if(tc48)begin
   last_a12<=chr_ain_orig[12];
   if(cpu_ce && delay_count!=0)begin
    delay_count<=delay_count-1'b1;
    if(delay_count==1)pending<=1;
   end
   if(chr_ain_orig[12])cooldown<=3;
   else if(cpu_ce && cooldown!=0)cooldown<=cooldown-1'b1;
   if(chr_ain_orig[12] && !last_a12 && cooldown==0)begin
    count<=next_count;reload<=0;
    if(next_count==0 && enabled)delay_count<=22;
   end
  end
  if(ce && prg_write)case(sel)
   16:begin p0<=prg_din[3:0];if(!tc48)horizontal<=prg_din[6];end
   17:p1<=prg_din[3:0];
   18:c0<=prg_din[5:0];
   19:c1<=prg_din[5:0];
   20:c2<=prg_din[6:0];
   21:c3<=prg_din[6:0];
   22:c4<=prg_din[6:0];
   23:c5<=prg_din[6:0];
   24:begin latch<=~prg_din;pending<=0;end
   25:begin count<=0;reload<=1;pending<=0;end
   26:enabled<=1;
   27:begin enabled<=0;pending<=0;end
   28:horizontal<=prg_din[6];
   default:;
  endcase
 end
end
wire [3:0] page=prg_ain[14] ? {3'b111,prg_ain[13]} : prg_ain[13] ? p1 : p0;
assign prg_aout=prg_ain<16'h2000 ? {14'h700,prg_ain[10:0]} : {8'd0,page,prg_ain[12:0]};
assign prg_allow=prg_ain<16'h2000 || (prg_ain[15] && !prg_write);
assign prg_dout=8'hff;
assign prg_bus_write=0;
assign prg_conflict=0;
assign has_savestate=1;
assign prg_conflict_d0=0;
assign has_flashsaves=0;
function automatic [6:0] bank(input [2:0] slot,input [5:0] b0,b1,input [6:0] b2,b3,b4,b5);
 case(slot)
  0,1:bank={b0,slot[0]};
  2,3:bank={b1,slot[0]};
  4:bank=b2;
  5:bank=b3;
  6:bank=b4;
  default:bank=b5;
 endcase
endfunction
wire [2:0] hs=game148_hint_logic[12:10];
wire [4:0] hreg=hs[2] ? {3'b101,hs[1:0]} : {4'b1001,hs[1]};
wire [6:0] hint=(game158_preview_write && sel==hreg) ?
 (hs[2] ? prg_din[6:0] : {prg_din[5:0],hs[0]}) : bank(hs,c0,c1,c2,c3,c4,c5);
assign game148_hint_physical={5'h10,hint,game148_hint_logic[9:0]};
assign vram_ce=chr_ain_orig[13];
assign vram_a10=horizontal ? chr_ain_orig[11] : chr_ain_orig[10];
assign chr_aout=vram_ce ? {11'h740,vram_a10,chr_ain_orig[9:0]} : {5'h10,bank(chr_ain_orig[12:10],c0,c1,c2,c3,c4,c5),chr_ain_orig[9:0]};
assign chr_dout=8'hff;
assign has_chr_dout=0;
assign chr_allow=0;
assign mapper_addr=0;
assign mapper_data_out=0;
assign mapper_prg_write=0;
assign mapper_ovr=0;
assign irq=tc48 && pending;
assign audio=audio_in;
assign diskside=0;
assign Savestate_MAPRAMReadData=0;
endmodule
