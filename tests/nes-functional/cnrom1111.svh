// CNROM, fixed 32 KiB PRG and sixteen 8 KiB CHR banks.
// prg_din is CPU data AND the addressed ROM byte (rtl/nes.v).
reg [3:0] bank;
wire [3:0] next_bank=(game158_preview_write && prg_ain[15]) ? prg_din[3:0] : bank;
always @(posedge clk) begin
 if(reset)bank<=0;
 else if(SaveStateBus_load && SaveStateBus_wren && !SaveStateBus_rst && SaveStateBus_Adr==32)
  bank<=SaveStateBus_Din[3:0];
 else if(ce && prg_write && prg_ain[15])bank<=prg_din[3:0];
end
assign SaveStateBus_Dout=SaveStateBus_Adr==32 && Savestate_MAPRAMAddr[2:0]==0 ?
                         {60'd0,bank} : 64'd0;
assign prg_aout=prg_ain<16'h2000 ? (25'h380000 | prg_ain[10:0]) :
                prg_ain[15] ? {10'd0,prg_ain[14:0]} : 25'h3fffff;
assign prg_allow=prg_ain<16'h2000 || (prg_ain[15] && !prg_write);
assign prg_conflict=prg_ain[15];
assign prg_dout=prg_ain[15:8];
assign vram_ce=chr_ain_orig[13];
assign vram_a10=chr_ain_orig[10];
assign chr_aout=vram_ce ? {11'h740,chr_ain_orig[10:0]} : {5'h10,bank,chr_ain_orig[12:0]};
assign game148_hint_physical={5'h10,next_bank,game148_hint_logic[12:0]};
assign chr_allow=0;
assign Savestate_MAPRAMReadData=0;
assign chr_dout=8'hff;
assign audio=audio_in;
assign has_savestate=1;
assign {irq,prg_bus_write,prg_conflict_d0,has_flashsaves,
 has_chr_dout,mapper_addr,mapper_data_out,mapper_prg_write,mapper_ovr,diskside}='0;
endmodule
