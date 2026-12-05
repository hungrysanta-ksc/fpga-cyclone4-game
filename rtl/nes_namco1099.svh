// SPDX-License-Identifier: MIT
// Body of cart_top. The size strap is synchronized while the core is held
// in reset. Both capacities have equal PRG and CHR lengths.
wire [4:0] port=prg_ain[15:11];
wire [4:0] lane={SaveStateBus_Adr[1:0],Savestate_MAPRAMAddr[2:0]};
wire [7:0] restored=Savestate_MAPRAMWriteData;
wire restore=restore_bank && paused && SaveStateBus_Adr[9:2]==8;
wire active=ce && !paused;
wire wr=active && prg_write;
reg [7:0] bank[0:15];
reg [15:0] counter;
reg pending;
reg [7:0] pointer;
reg [7:0] cpu_latch;
wire [3:0] page=chr_ain_orig[13] ? {2'b10,chr_ain_orig[11:10]} : {1'b0,chr_ain_orig[12:10]};
wire [7:0] chr=bank[page];
wire [3:0] predicted_page=game148_hint_logic[13] ? {2'b10,game148_hint_logic[11:10]} : {1'b0,game148_hint_logic[12:10]};
// During checkpoint capture the PPU is stopped. Reuse its look-ahead
// read port for the serial register dump instead of a third 16:1 mux.
wire [7:0] predicted=bank[paused ? lane[3:0] : predicted_page];
wire ram_nt=chr_ain_orig[13] || !(chr_ain_orig[12]?bank[13][7]:bank[13][6]);
assign vram_ce=ram_nt && &chr[7:5];
assign vram_a10=chr[0];
assign chr_aout=vram_ce ? {11'h740,vram_a10,chr_ain_orig[9:0]} :
               {4'h8,chr[7] && !half_size,chr[6:0],chr_ain_orig[9:0]};
assign game148_hint_physical={4'h8,predicted[7] && !half_size,predicted[6:0],game148_hint_logic[9:0]};
wire [4:0] selected=prg_ain[14:13]==3 ? 5'h1f : bank[{2'b11,prg_ain[14:13]}][4:0];
wire work_ram=prg_ain[15:13]==3;
wire writable=bank[15][6] && !bank[15][prg_ain[12:11]];
assign prg_aout=prg_ain<16'h2000 ? (25'h380000 | prg_ain[10:0]) :
                work_ram ? (25'h3c0000 | prg_ain[12:0]) :
                prg_ain[15] ? {7'b0,selected[4] && !half_size,selected[3:0],prg_ain[12:0]} : 25'h3fffff;
assign prg_allow=prg_ain<16'h2000 || (work_ram && (!prg_write || writable)) || (prg_ain[15] && !prg_write);
assign irq=pending;
wire audio_port=port==9;
wire [7:0] wave_q;
wire [7:0] port_q=audio_port ? wave_q : port==10 ? counter[7:0] : counter[15:8];
assign prg_bus_write=audio_port || port==10 || port==11;
assign prg_dout=prg_read ? port_q : cpu_latch;
assign chr_dout=8'hff;
assign chr_allow=0;
assign {prg_conflict,has_savestate,prg_conflict_d0,has_flashsaves,
 has_chr_dout,mapper_addr,mapper_data_out,mapper_prg_write,mapper_ovr,diskside}='0;
always @(posedge clk)begin
 if(reset)begin
  for(int i=0;i<16;i++)bank[i]<=0;
  bank[8]<=8'he0;bank[9]<=8'he0;bank[10]<=8'he1;bank[11]<=8'he1;
  counter<=0;pending<=0;pointer<=0;cpu_latch<=0;
 end else if(restore)begin
  if(!lane[4])bank[lane[3:0]]<=restored;
  case(lane)
   16:counter[7:0]<=restored;
   17:counter[15:8]<=restored;
   18:pointer<=restored;
   19:pending<=restored[0];
  endcase
 end else if(active)begin
  if(prg_read)cpu_latch<=port_q;
  if(prg_write && prg_ain[15])bank[port[3:0]]<=prg_din;
  if(prg_write && port==31)pointer<=prg_din;
  else if(audio_port && (prg_write||prg_read) && pointer[7])pointer[6:0]<=pointer[6:0]+1'b1;
  if(prg_write && (port==10 || port==11))begin
   if(port==10)counter[7:0]<=prg_din;else counter[15:8]<=prg_din;
   pending<=0;
  end else if(counter[15] && !(&counter[14:0]))begin
   counter<=counter+1'b1;
   if(counter==16'hfffe)pending<=1;
  end
 end
end

// 128-byte internal wave RAM. Independent synchronous CPU/save and
// oscillator ports. One time-multiplexed channel every 15 CPU clocks.
reg [7:0] wave[0:127];
reg [7:0] wave_cpu,wave_audio;
reg [3:0] step;
reg [2:0] channel,channels;
reg [23:0] phase;
reg [7:0] freq,position;
reg [3:0] volume;
reg carry;
reg signed [7:0] dac;
wire play=active && !bank[12][6];
wire [6:0] cpu_addr=paused ? Savestate_MAPRAMAddr[6:0] : pointer[6:0];
wire cpu_store=paused ? Savestate_MAPRAMWrEn : wr && audio_port;
wire [7:0] cpu_data=paused ? restored : prg_din;
wire [6:0] wave_addr=step==8 ? position[7:1] : {1'b1,channel,step[2:0]};
wire update=play && (step==9 || step==11 || step==13);
wire [7:0] phase_byte=step==9 ? phase[7:0] : step==11 ? phase[15:8] : phase[23:16];
always @(posedge clk)begin
 wave_cpu<=wave[cpu_addr];
 if(cpu_store)wave[cpu_addr]<=cpu_data;
end
always @(posedge clk)begin
 wave_audio<=wave[wave_addr];
 if(update && !(cpu_store && cpu_addr==wave_addr))wave[wave_addr]<=phase_byte;
end
assign wave_q=wave_cpu;
assign Savestate_MAPRAMReadData=wave_cpu;
wire [8:0] sum={1'b0,wave_audio}+{1'b0,freq}+carry;
// At step 5, freq[7:2]*4 is 256 minus the waveform length.
// The same byte adder gives both the wrap flag and the wrapped index.
wire [8:0] high={1'b0,wave_audio}+freq[1:0]+carry;
wire [3:0] nibble=position[0]?wave_audio[7:4]:wave_audio[3:0];
(* multstyle = "dsp" *) wire signed [7:0] product=$signed({~nibble[3],nibble[2:0]})*$signed({1'b0,volume});
always @(posedge clk)begin
 if(reset)begin
  step<=0;channel<=7;channels<=0;phase<=0;freq<=0;position<=0;volume<=0;carry<=0;dac<=0;
 end else begin
  if(cpu_store && cpu_addr==127)channels<=cpu_data[6:4];
  if(restore)case(lane)
   20:{channel,step}<=restored[6:0];
   21:phase[7:0]<=restored;
   22:phase[15:8]<=restored;
   23:phase[23:16]<=restored;
   24:freq<=restored;
   25:position<=restored;
   26:{carry,volume}<=restored[4:0];
   27:dac<=restored;
  endcase
  else if(active && bank[12][6])begin
   // Don't finish a partial phase update with registers from before mute.
   step<=0;channel<=7;
  end else if(play)begin
   step<=step==14?0:step+1'b1;
   case(step)
    0:begin freq<=wave_audio;carry<=0;end
    1:{carry,phase[7:0]}<=sum;
    2,4:freq<=wave_audio;
    3:{carry,phase[15:8]}<=sum;
    5:phase[23:16]<=sum[8] ? sum[7:0] : high[7:0];
    6:position<=phase[23:16]+wave_audio;
    7:volume<=wave_audio[3:0];
    8:dac<=product;
    14:channel<=channel<=7-channels ? 7 : channel-1'b1;
   endcase
  end
 end
end
assign audio=bank[12][6] ? audio_in : audio_in-{{3{dac[7]}},dac,5'b0};
// Bytes 28..31 are reserved and must produce deterministic checkpoint CRCs.
wire [127:0] misc={32'b0,dac,3'b0,carry,volume,position,freq,phase,1'b0,channel,step,7'b0,pending,pointer,counter};
wire [7:0] saved=lane[4] ? misc[lane[3:0]*8+:8] : predicted;
assign SaveStateBus_Dout=paused && SaveStateBus_Adr[9:2]==8 ? {56'd0,saved} : 0;
endmodule
