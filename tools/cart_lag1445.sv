// SPDX-License-Identifier: MIT
wire [15:0] cpu=prg_ain;
wire [7:0] data=prg_din;
wire [3:0] page=cpu[15:12];
wire odd=cpu[4];
wire [2:0] index={~cpu[13],cpu[12],odd};
reg [5:0] bank0,bank1,bank2,fm_addr;
reg ram_en,mute,enabled,pending,after_ack,cycle_mode;
reg [1:0] mirror;
reg [7:0] counter,reload_value;
reg [8:0] prescaler;
reg [2:0] pages[0:7];
wire [2:0] lane=Savestate_MAPRAMAddr[2:0];
wire [63:0] saved={7'd0,fm_addr,mute,ram_en,mirror,pending,cycle_mode,enabled,after_ack,prescaler,counter,reload_value,bank2,bank1,bank0};
assign SaveStateBus_Dout=SaveStateBus_Adr==32 ? {56'd0,saved[8*lane+:8]} : SaveStateBus_Adr==33 ? {61'd0,pages[lane]} : 0;
integer i;
always @(posedge clk)begin
 if(reset)begin
  {fm_addr,mute,ram_en,mirror,pending,cycle_mode,enabled,after_ack,prescaler,counter,reload_value,bank2,bank1,bank0}<=0;
  for(i=0;i<8;i=i+1)pages[i]<=0;
 end else if(SaveStateBus_load && SaveStateBus_wren)begin
  if(SaveStateBus_Adr==32)
   {fm_addr,mute,ram_en,mirror,pending,cycle_mode,enabled,after_ack,prescaler,counter,reload_value,bank2,bank1,bank0}<=SaveStateBus_Din[56:0];
  if(SaveStateBus_Adr==33)
   for(i=0;i<8;i=i+1)pages[i]<=SaveStateBus_Din[8*i+:3];
 end else if(ce)begin
  if(enabled)begin
   if(!cycle_mode)prescaler<=prescaler+(prescaler<=3?9'd338:9'd509);
   if(cycle_mode || prescaler<=3)begin
    counter<=(&counter) ? reload_value : counter+1'b1;
    if(&counter)pending<=1;
   end
  end
  if(prg_write)case(page)
   8:if(odd)bank1<=data[5:0];else bank0<=data[5:0];
   9:if(!odd)bank2<=data[5:0];else if(!cpu[5] && !mute)fm_addr<=data[5:0];
   10,11,12,13:pages[index]<=data[2:0];
   14:if(odd)reload_value<=data;else begin {ram_en,mute}<=data[7:6];mirror<=data[1:0];end
   15:if(odd)begin enabled<=after_ack;pending<=0;end
      else begin
       {cycle_mode,enabled,after_ack}<=data[2:0];pending<=0;
       if(data[1])begin counter<=reload_value;prescaler<=341;end
      end
  endcase
 end
end
wire [5:0] bank=cpu[14] ? (cpu[13]?6'd63:bank2) : (cpu[13]?bank1:bank0);
assign irq=pending;
wire work_ram=ram_en && cpu[15:13]==3;
assign prg_aout=cpu<16'h2000 ? (25'h380000 | cpu[10:0]) :
                work_ram ? (25'h3c0000 | cpu[12:0]) :
                cpu[15] ? {6'd0,bank,cpu[12:0]} : 25'h3fffff;
assign prg_allow=cpu<16'h2000 || work_ram || (cpu[15] && !prg_write);
assign vram_ce=chr_ain_orig[13];
assign vram_a10=mirror[1] ? mirror[0] : (mirror[0]?chr_ain_orig[11]:chr_ain_orig[10]);
assign chr_aout=vram_ce ? {11'h740,vram_a10,chr_ain_orig[9:0]} : {9'h100,pages[chr_ain_orig[12:10]],chr_ain_orig[9:0]};
wire bypass=game158_preview_write && page>=10 && page<=13 && index==game148_hint_logic[12:10];
assign game148_hint_physical={9'h100,bypass?data[2:0]:pages[game148_hint_logic[12:10]],game148_hint_logic[9:0]};
assign chr_allow=1;
assign prg_dout=cpu[15:8];
assign chr_dout=8'hff;
assign {prg_bus_write,prg_conflict,has_savestate,prg_conflict_d0,has_flashsaves,
 has_chr_dout,mapper_addr,mapper_data_out,mapper_prg_write,mapper_ovr,diskside}='0;
lag_fm1445 synth(clk,reset,mute,ce && prg_write && page==9 && odd && cpu[5],fm_addr,data,
 Savestate_MAPRAMactive,Savestate_MAPRAMWrEn,Savestate_MAPRAMAddr[9:0],Savestate_MAPRAMWriteData,Savestate_MAPRAMReadData,audio_in,audio);
endmodule

// Six time-shared two-operator voices. 12*32 clocks plus 48 idle clocks.
module lag_fm1445(input clk,reset,mute,wr,input [5:0] reg_addr,input [7:0] data,
 input save,restore,input [9:0] addr,input [7:0] din,output [7:0] dout,
 input [15:0] inverted,output [15:0] mixed);
reg [8:0] tick;
wire [4:0] t=tick[4:0];
wire [3:0] op=tick[8:5];
wire carrier=op[0];
wire [2:0] ch=op[3:1];
wire [2:0] sub={~t[2],t[1],carrier};
reg [7:0] fnum,voice;
reg [4:0] key;
reg [3:0] ratio;
reg [3:0] level;
reg [17:0] phase;
reg [6:0] angle;
reg [3:0] attenuation;
reg [7:0] modulation;
reg [10:0] sum;
reg [10:0] sample;
// GENERATE TABLES
(* ramstyle="M9K, no_rw_check" *) reg [7:0] mem[0:127];
integer init;
initial for(init=0;init<128;init=init+1) mem[init]=0;
reg [7:0] q,external_q;
assign dout=(|addr[9:7])?0:external_q;
wire [6:0] ext=save ? addr[6:0] : {1'b0,reg_addr};
wire [6:0] state_addr={1'b1,t[1:0],op};
reg [6:0] at;
always @* case(t)
 0:at={4'b0010,ch};
 1:at={4'b0100,ch};
 2:at={4'b0110,ch};
 4,6:at={4'd0,sub};
 default:at=state_addr;
endcase
wire active=!reset && !save && op<12;
always @(posedge clk)begin
 if(save ? (restore && !(|addr[9:7])) : (wr && !mute)) mem[ext]<=save ? din:data;
 external_q<=mem[ext];
end
always @(posedge clk)begin
 if(active && t>=16 && t<=18)mem[at]<=phase[7:0];
 q<=mem[at];
end
wire [7:0] patch_byte=(|voice[7:4])?preset:q;
wire [20:0] increment={key[0],fnum}*factor;
always @(posedge clk)begin
 if(reset || save)begin tick<=0;sum<=0;sample<=0;end
 else begin
  tick<=tick==431?0:tick+1'b1;
  if(op<12)case(t)
   1:fnum<=q;
   2:key<=q[4:0];
   3:voice<=q;
   5:ratio<=patch_byte[3:0];
   7:level<=carrier ? voice[3:0] : patch_byte[5:2];
   9:phase[7:0]<=q;
   10:phase[15:8]<=q;
   11:phase[17:16]<=q[1:0];
   12:phase<=phase+increment[19:2];
   13:begin angle<=phase[17:11]+(carrier?modulation[6:0]:7'd0);attenuation<=key[4]?level:15;end
   16,17:phase<=phase>>8;
   19:if(carrier)sum<=sum-{{3{wave[7]}},wave};else modulation<=wave;
  endcase
  if(tick==384)begin sample<=sum;sum<=0;end
 end
end
assign mixed={1'b0,inverted[15:1]}+{1'b0,mute?11'h400:{~sample[10],sample[9:0]},4'b0};
endmodule
