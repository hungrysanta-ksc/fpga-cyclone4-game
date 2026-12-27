// SPDX-License-Identifier: MIT
// VRC3 in a fixed 128 KiB vertical cartridge. One cart_ce per M2,
// including DMA. A CPU write takes effect after this cycle's timer tick.
reg [2:0] page;
reg [15:0] reload_value, counter;
reg after_ack, enabled, small_counter, pending;
wire [39:0] image = {1'b0, pending, small_counter, enabled, after_ack,
                     page, counter, reload_value};
assign SaveStateBus_Dout = SaveStateBus_Adr==32 && Savestate_MAPRAMAddr[2:0]<5 ?
                           {56'b0, image[Savestate_MAPRAMAddr[2:0]*8+:8]} : 64'b0;
wire [15:0] incremented = counter + 16'd1;
wire overflow = (&counter[7:0]) && (small_counter || (&counter[15:8]));
always @(posedge clk) begin
 if(reset)begin
  {pending,small_counter,enabled,after_ack,page,counter,reload_value}<=39'd0;
 end else if(SaveStateBus_load && SaveStateBus_wren && SaveStateBus_Adr==32)begin
  {pending,small_counter,enabled,after_ack,page,counter,reload_value}<=SaveStateBus_Din[38:0];
 end else if(ce && !paused)begin
  if(enabled)begin
   counter[7:0] <= overflow ? reload_value[7:0] : incremented[7:0];
   if(!small_counter) counter[15:8] <= overflow ? reload_value[15:8] : incremented[15:8];
   if(overflow) pending<=1;
  end
  if(prg_write && prg_ain[15])case(prg_ain[14:12])
   0,1,2,3: reload_value[prg_ain[13:12]*4+:4]<=prg_din[3:0];
   4:begin
    {small_counter,enabled,after_ack}<=prg_din[2:0];
    if(prg_din[1])counter<=reload_value;
    pending<=0;
   end
   5:begin pending<=0;enabled<=after_ack;end
   7:page<=prg_din[2:0];
   default: ;
  endcase
 end
end
assign irq=pending;
wire [2:0] bank=prg_ain[14] ? 3'd7 : page;
wire work_ram=prg_ain[15:13]==3'b011;
assign prg_conflict=1'b0;
assign prg_aout=prg_ain<16'h2000 ? (25'h380000 | prg_ain[10:0]) :
                work_ram ? (25'h3c0000 | prg_ain[12:0]) :
                prg_ain[15] ? {8'd0,bank,prg_ain[13:0]} : 25'h3fffff;
assign vram_a10=chr_ain_orig[10];
