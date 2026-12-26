// SPDX-License-Identifier: MIT
// Bandai LZ93D50 with unbanked 8 KiB CHR RAM and gated 8 KiB battery RAM.
reg [7:0] outer_lines;
reg [3:0] bank;
reg [1:0] mirror;
reg [15:0] latch,counter;
reg writable,pending,enabled;
wire [63:0] packed_state={15'b0,outer_lines,writable,mirror,bank,pending,enabled,latch,counter};
assign SaveStateBus_Dout=SaveStateBus_Adr==32 && !reset ?
 {56'd0,packed_state[8*Savestate_MAPRAMAddr[2:0]+:8]} : 64'd0;
always @(posedge clk) begin
 if(reset)begin
  outer_lines<=0;bank<=0;mirror<=0;writable<=0;pending<=0;enabled<=0;latch<=0;counter<=0;
 end else if(SaveStateBus_load)begin
  if(SaveStateBus_wren && !SaveStateBus_rst && SaveStateBus_Adr==32)
   {outer_lines,writable,mirror,bank,pending,enabled,latch,counter}<=SaveStateBus_Din[48:0];
 end else if(ce && !paused)begin
  if(enabled)begin
   if(counter==0)pending<=1;
   counter<=counter-1'b1;
  end
  if(prg_write && prg_ain[15])case(prg_ain[3:0])
   0,1,2,3,4,5,6,7:outer_lines[prg_ain[2:0]]<=prg_din[0];
   8:bank<=prg_din[3:0];
   9:mirror<=prg_din[1:0];
   10:begin enabled<=prg_din[0];counter<=latch;pending<=0;end
   11:latch[7:0]<=prg_din;
   12:latch[15:8]<=prg_din;
   13:writable<=prg_din[5];
  endcase
 end
end
assign prg_aout=prg_ain<16'h2000 ? {14'h700,prg_ain[10:0]} :
 prg_ain[15] ? {6'd0,|outer_lines,prg_ain[14] ? 4'hf : bank,prg_ain[13:0]} :
 {12'h1e0,prg_ain[12:0]};
assign prg_allow=prg_ain<16'h2000 || (prg_ain[15] && !prg_write) || (prg_ain[15:13]==3 && writable);
assign prg_dout=8'hff;
assign vram_ce=chr_ain_orig[13];
assign vram_a10=mirror[1] ? mirror[0] : mirror[0] ? chr_ain_orig[11] : chr_ain_orig[10];
assign chr_aout=vram_ce ? {11'h740,vram_a10,chr_ain_orig[9:0]} : {9'h100,chr_ain_orig[12:0]};
assign game148_hint_physical={9'h100,game148_hint_logic[12:0]};
assign chr_allow=1;
assign chr_dout=8'hff;
assign irq=pending;
assign audio=audio_in;
assign {prg_bus_write,prg_conflict,has_savestate,prg_conflict_d0,has_flashsaves,
 has_chr_dout,mapper_addr,mapper_data_out,mapper_prg_write,mapper_ovr,diskside,Savestate_MAPRAMReadData}='0;
endmodule
