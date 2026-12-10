// Four-bit UxROM latch. The upper 16 KiB always selects the last page.
// Restore the latch before resuming the CPU, including on a write boundary.
reg [3:0] page;
always @(posedge clk) begin
 if(reset)page<=0;
 else if(SaveStateBus_load && SaveStateBus_wren && SaveStateBus_Adr==32)
  page<=SaveStateBus_Din[3:0];
 else if(ce && prg_write && prg_ain[15])page<=prg_din[3:0];
end
assign SaveStateBus_Dout=SaveStateBus_Adr==32 && Savestate_MAPRAMAddr[2:0]==0 ?
                         {60'd0,page} : 64'd0;
assign prg_aout=prg_ain<16'h2000 ? (25'h380000 | prg_ain[10:0]) :
                prg_ain[15] ? {7'd0,(prg_ain[14] ? 4'hf : page),prg_ain[13:0]} : 25'h3fffff;
assign prg_allow=prg_ain<16'h2000 || (prg_ain[15] && !prg_write);
assign prg_dout=prg_ain[15:8];
assign vram_ce=chr_ain_orig[13];
assign vram_a10=chr_ain_orig[10];
assign chr_aout=vram_ce ? {11'h740,chr_ain_orig[10:0]} : {9'h100,chr_ain_orig[12:0]};
assign game148_hint_physical={9'h100,game148_hint_logic[12:0]};
assign chr_allow=1'b1;
assign Savestate_MAPRAMReadData=0;
assign chr_dout=8'hff;
assign audio=audio_in;
assign has_savestate=1;
assign {irq,prg_bus_write,prg_conflict,prg_conflict_d0,has_flashsaves,
 has_chr_dout,mapper_addr,mapper_data_out,mapper_prg_write,mapper_ovr,diskside}='0;
endmodule
