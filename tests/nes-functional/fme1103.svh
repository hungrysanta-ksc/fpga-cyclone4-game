// FME-7, 128 KiB PRG ROM, 256 KiB CHR ROM and a single 8 KiB work RAM.
reg [63:0] chr;
reg [11:0] banks;
reg [7:0] low;
reg [3:0] command;
reg [1:0] mirror;
reg [15:0] counter;
reg count_enable, irq_enable, pending;
wire [63:0] state1={19'd0,pending,irq_enable,count_enable,counter,mirror,command,low,banks};
wire [63:0] word_out=SaveStateBus_Adr==32 ? chr : SaveStateBus_Adr==33 ? state1 : 64'd0;
assign SaveStateBus_Dout=reset ? 64'd0 : {56'd0,word_out[8*Savestate_MAPRAMAddr[2:0]+:8]};
always @(posedge clk) begin
 if(reset)begin
  chr<=0;banks<=0;low<=0;command<=0;mirror<=1;counter<=0;
  count_enable<=0;irq_enable<=0;pending<=0;
 end else if(SaveStateBus_load)begin
  if(SaveStateBus_wren && !SaveStateBus_rst)case(SaveStateBus_Adr)
   32:chr<=SaveStateBus_Din;
   33:{pending,irq_enable,count_enable,counter,mirror,command,low,banks}<=SaveStateBus_Din[44:0];
   default:;
  endcase
 end else if(ce && !paused)begin
  if(count_enable)begin
   counter<=counter-16'd1;
   if(counter==0 && irq_enable)pending<=1;
  end
  if(prg_write && prg_ain[15:13]==4)command<=prg_din[3:0];
  if(prg_write && prg_ain[15:13]==5)case(command)
   8:low<=prg_din;
   9:banks[3:0]<=prg_din[3:0];
   10:banks[7:4]<=prg_din[3:0];
   11:banks[11:8]<=prg_din[3:0];
   12:mirror<=prg_din[1:0];
   13:begin count_enable<=prg_din[7];irq_enable<=prg_din[0];pending<=0;end
   14:counter[7:0]<=prg_din;
   15:counter[15:8]<=prg_din;
   default:chr[8*command[2:0]+:8]<=prg_din;
  endcase
 end
end
wire lo=prg_ain[15:13]==3;
wire [3:0] page=lo ? low[3:0] : prg_ain[14:13]==0 ? banks[3:0] :
 prg_ain[14:13]==1 ? banks[7:4] : prg_ain[14:13]==2 ? banks[11:8] : 4'hf;
wire ram=lo && low[6];
assign prg_aout=prg_ain<16'h2000 ? {14'h700,prg_ain[10:0]} :
 ram ? {12'h1e0,prg_ain[12:0]} : {8'd0,page,prg_ain[12:0]};
assign prg_allow=prg_ain<16'h2000 || (ram ? low[7] : (lo||prg_ain[15]) && !prg_write);
assign prg_dout=8'hff;
assign prg_bus_write=0;
assign prg_conflict=0;
assign has_savestate=1;
assign prg_conflict_d0=0;
assign has_flashsaves=0;
wire [7:0] pattern=chr[8*chr_ain_orig[12:10]+:8];
wire preview=game158_preview_write && prg_ain[15:13]==5 && command=={1'b0,game148_hint_logic[12:10]};
wire [7:0] hint=preview ? prg_din : chr[8*game148_hint_logic[12:10]+:8];
assign game148_hint_physical={4'h8,hint,game148_hint_logic[9:0]};
assign vram_ce=chr_ain_orig[13];
assign vram_a10=mirror[1] ? mirror[0] : mirror[0] ? chr_ain_orig[11] : chr_ain_orig[10];
assign chr_aout=vram_ce ? {11'h740,vram_a10,chr_ain_orig[9:0]} : {4'h8,pattern,chr_ain_orig[9:0]};
assign chr_dout=8'hff;
assign has_chr_dout=0;
assign chr_allow=0;
assign mapper_addr=0;
assign mapper_data_out=0;
assign mapper_prg_write=0;
assign mapper_ovr=0;
assign irq=pending;
assign audio=audio_in;
assign diskside=0;
assign Savestate_MAPRAMReadData=0;
endmodule
