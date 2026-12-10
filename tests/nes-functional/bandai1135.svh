// Bandai LZ93D50, mapper 159. The paused memory walker and serial
// controller use the same first 128 bytes of the cartridge RAM port.
// Byte-aligned selection avoids two 7*index barrel shifters. The
// checkpoint stays packed and keeps the same 56 active CHR bits.
reg [63:0] chr;
wire [55:0] packed_chr;
wire [63:0] restored_chr;
genvar i;
generate for(i=0;i<8;i=i+1)begin: unpack_bank
 assign packed_chr[7*i+:7]=chr[8*i+:7];
 assign restored_chr[8*i+:8]={1'b0,SaveStateBus_Din[7*i+:7]};
end endgenerate
reg [3:0] bank;
reg [1:0] mirror;
reg [15:0] counter,latch;
reg enabled,pending;
localparam IDLE=0,ADDR=1,ACK_ADDR=2,READ_DATA=3,WRITE_DATA=4,ACK_WRITE=5,MASTER_ACK=6;
reg [2:0] phase;
reg [3:0] count;
reg [6:0] pointer;
reg [7:0] data;
reg scl,sda,serial_out,reading;
wire port_write=prg_write && prg_ain[15] && prg_ain[3:0]==13;
wire ck=prg_din[5],di=prg_din[6];
wire commit=port_write && scl && !ck && phase==WRITE_DATA && count==8;
wire [63:0] state0={2'd0,mirror,bank,packed_chr};
wire [63:0] state1={4'd0,reading,serial_out,sda,scl,data,pointer,count,phase,pending,enabled,latch,counter};
wire [63:0] word_out=SaveStateBus_Adr==32 ? state0 : SaveStateBus_Adr==33 ? state1 : 64'd0;
assign SaveStateBus_Dout=reset ? 64'd0 : {56'd0,word_out[8*Savestate_MAPRAMAddr[2:0]+:8]};
always @(posedge clk)begin
 if(reset)begin
  chr<=0;bank<=0;mirror<=1;counter<=0;latch<=0;enabled<=0;pending<=0;
  phase<=IDLE;count<=0;pointer<=0;data<=0;scl<=0;sda<=0;serial_out<=1;reading<=0;
 end else if(SaveStateBus_load)begin
  if(SaveStateBus_wren && !SaveStateBus_rst)case(SaveStateBus_Adr)
   32:begin {mirror,bank}<=SaveStateBus_Din[61:56];chr<=restored_chr;end
   33:{reading,serial_out,sda,scl,data,pointer,count,phase,pending,enabled,latch,counter}<=SaveStateBus_Din[59:0];
   default:;
  endcase
 end else if(ce && !paused)begin
  if(enabled)begin
   if(counter==0)pending<=1;
   counter<=counter-1'b1;
  end
  if(prg_write && prg_ain[15])case(prg_ain[3:0])
   0,1,2,3,4,5,6,7:chr[8*prg_ain[2:0]+:8]<={1'b0,prg_din[6:0]};
   8:bank<=prg_din[3:0];
   9:mirror<=prg_din[1:0];
   10:begin enabled<=prg_din[0];counter<=latch;pending<=0;end
   11:latch[7:0]<=prg_din;
   12:latch[15:8]<=prg_din;
   13:begin
    scl<=ck;sda<=di;
    if(scl && ck && sda!=di)begin
     phase<=di ? IDLE : ADDR;
     count<=0;serial_out<=1;
    end else if(!scl && ck)case(phase)
     ADDR:begin
      if(count<7)pointer<={di,pointer[6:1]};
      else begin reading<=di;data<=mapper_data_in;end
      count<=count+1'b1;
     end
     ACK_ADDR,ACK_WRITE:serial_out<=0;
     WRITE_DATA:begin data<={di,data[7:1]};count<=count+1'b1;end
     READ_DATA:begin serial_out<=data[0];data<={1'b0,data[7:1]};count<=count+1'b1;end
     MASTER_ACK:begin reading<=!di;data<=mapper_data_in;end
     default:;
    endcase
    else if(scl && !ck)case(phase)
     ADDR:if(count==8)phase<=ACK_ADDR;
     ACK_ADDR,MASTER_ACK:begin
      count<=0;serial_out<=1;
      phase<=phase==MASTER_ACK && !reading ? IDLE : reading ? READ_DATA : WRITE_DATA;
     end
     READ_DATA,WRITE_DATA:if(count==8)begin
      phase<=phase==READ_DATA ? MASTER_ACK : ACK_WRITE;
      pointer<=pointer+1'b1;serial_out<=1;
     end
     ACK_WRITE:begin phase<=IDLE;serial_out<=1;end
     default:;
    endcase
   end
   default:;
  endcase
 end
end
// cart_pre exposes the pointer for four clocks before cart_ce samples RAM.
assign prg_aout=prg_ain<16'h2000 ? {14'h700,prg_ain[10:0]} :
 port_write ? {12'h1e0,6'd0,pointer} : {7'd0,prg_ain[14] ? 4'hf : bank,prg_ain[13:0]};
assign prg_allow=prg_ain<16'h2000 || (prg_ain[15] && !prg_write);
assign mapper_prg_write=commit && ce && !paused && !reset && !SaveStateBus_load;
assign mapper_data_out=data;
assign prg_bus_write=prg_ain[15:13]==3;
assign prg_dout={prg_from_ram[7:5],serial_out,1'b0,prg_from_ram[2:0]};
assign mapper_addr=0;
assign mapper_ovr=0;
assign prg_conflict=0;
assign prg_conflict_d0=0;
assign has_savestate=1;
assign has_flashsaves=0;
wire preview=game158_preview_write && prg_ain[15] && prg_ain[3:0]=={1'b0,game148_hint_logic[12:10]};
wire [6:0] hint=preview ? prg_din[6:0] : chr[8*game148_hint_logic[12:10]+:7];
assign game148_hint_physical={5'h10,hint,game148_hint_logic[9:0]};
assign vram_ce=chr_ain_orig[13];
assign vram_a10=mirror[1] ? mirror[0] : mirror[0] ? chr_ain_orig[11] : chr_ain_orig[10];
assign chr_aout=vram_ce ? {11'h740,vram_a10,chr_ain_orig[9:0]} :
 {5'h10,chr[8*chr_ain_orig[12:10]+:7],chr_ain_orig[9:0]};
assign chr_dout=8'hff;
assign has_chr_dout=0;
assign chr_allow=0;
assign irq=pending;
assign audio=audio_in;
assign diskside=0;
assign Savestate_MAPRAMReadData=0;
endmodule
