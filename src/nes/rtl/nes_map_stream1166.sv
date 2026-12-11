// SPDX-License-Identifier: MIT
// Pilot: byte strobes from the SPI receiver. Reserve between BG and OBJ.
// One fixed shape only. Any other shape must take the cold path.
module nes_map_stream1166 #(
 parameter integer VALUES=38, RUNS=24,
 localparam integer PAIRS=8+4*VALUES, HALF=8+2*(RUNS+VALUES)
)(
 input wire clk,reset,stop,start,valid,last,
 input wire [7:0] rx,
 input wire [15:0] epoch,base_gen,generation,input wire bank,
 output wire begin_valid,input wire begin_ready,
 output wire byte_valid,input wire byte_ready,output wire [7:0] data,
 output wire seal,output reg complete,fault
);
 reg active,claimed,finished;
 reg [8:0] pos,send_at;
 reg [7:0] lo;
 reg [9:0] previous;
 reg [4:0] runs;
 reg [1:0] length;
 reg [15:0] tag;
 reg [15:0] words[0:131];
 wire [15:0] w={rx,lo};
 wire enabled=active&&!fault&&!stop&&!reset;
 assign begin_valid=enabled&&!claimed;
 assign byte_valid=enabled&&finished&&claimed&&send_at<2*HALF;
 assign seal=enabled&&finished&&claimed&&send_at==2*HALF;
 wire [15:0] selected=words[byte_valid ? send_at[8:1] : 8'd0];
 assign data=send_at[0]?selected[15:8]:selected[7:0];

 always @(posedge clk)begin
  if(reset||stop)begin
   active<=0;claimed<=0;finished<=0;complete<=0;fault<=0;
   pos<=0;send_at<=0;runs<=0;length<=0;previous<=0;lo<=0;tag<=0;
  end else begin
   complete<=0;
   if(start)begin
    if(active||fault)fault<=1;
    else begin
     active<=1;claimed<=0;finished<=0;runs<=0;length<=0;pos<=0;send_at<=0;
    end
   end
   if(begin_valid&&begin_ready)claimed<=1;
   if(valid)begin
    if(!enabled||finished||last!=(pos==PAIRS+HALF-1))fault<=1;
    else begin
     pos<=pos+1'b1;
     if(!pos[0])lo<=rx;
     else if(pos<8)begin
      case(pos)
       1:if(w!=epoch)fault<=1;
       3:if(w!=base_gen)fault<=1;
       5:if(w!=generation)fault<=1;
       7:if(w!={bank,15'(VALUES)})fault<=1;
      endcase
      words[pos[2:1]]<=pos==7?{bank,15'(RUNS)}:w;
     end else if(pos<PAIRS)begin
      if(!pos[1])begin
       if(w>=768||(runs!=0&&w<=previous))fault<=1;
       else if(runs!=0&&w==previous+1'b1)begin
        if(length==3)fault<=1;
        else begin length<=length+1'b1;tag<=tag+16'd1024;end
       end else if(runs>=RUNS)fault<=1;
       else begin runs<=runs+1'b1;length<=1;tag<=16'd1024+w;end
       previous<=w[9:0];
      end else begin
       // Update the current run on the high byte of its value.
       words[3+runs]<=tag;
       words[2+RUNS+pos[7:2]]<=w;
      end
     end else begin
      // Independent reverse scan from the ARM, copied without re-encoding.
      words[pos[8:1]-PAIRS/2+HALF/2]<=w;
      if(last)begin
       if(runs!=RUNS)fault<=1;
       else finished<=1;
      end
     end
    end
   end
   if(byte_valid&&byte_ready)send_at<=send_at+1'b1;
   if(seal)begin active<=0;complete<=1;end
  end
 end
endmodule
