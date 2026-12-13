// SPDX-License-Identifier: MIT
// One sequential address checker covers snapshot loading and both byte comparisons.
// retired/op/generation come from the packet endpoint's independently checked ACK.
module nes_map_bus1184(
 input wire clk,reset,active,stop,
 input wire retired,input wire [7:0] op,input wire [15:0] generation,
 input wire write_event,input wire [23:0] addr,input wire [7:0] din,
 output wire [7:0] status
);
 localparam IDLE=0,LOAD=1,LOADED=2,SEALED=3,BASE=4,BASE_OK=5,VRAM=6,OK=7,FAIL=8;
 reg [3:0] state;
 reg [10:0] cursor;
 reg region,seen_final,consecutive,admitted;
 reg [15:0] next_generation;
 wire enabled=active && !reset && !stop;
 wire same=generation==next_generation;
 wire final_ack=op==3;
 always @(posedge clk)begin
  if(!enabled)begin seen_final<=0;consecutive<=0;admitted<=0;end
  else if(retired)begin
   admitted<=same && consecutive && !final_ack;
   if(final_ack)begin
    seen_final<=1;consecutive<=same && seen_final;
    next_generation<=generation+16'd1;
   end
  end
 end

 wire cmd=write_event && addr==24'h00606c;
 wire select_window=write_event && addr[23:16]==8'h40 && addr[10:9]!=2'b11;
 wire snapshot=select_window && addr[15:11]==5'h0d;
 wire prior=select_window && addr[15:11]==5'h0e;
 wire physical=select_window && addr[15:11]==5'h0c;
 wire addressed=addr[10:0]==cursor;
 wire compare_read=(state==BASE && prior) || (state==VRAM && physical);
 wire arrived=snapshot || prior || physical;
 wire invalidated=retired && (!same || final_ack);
 reg [7:0] sampled,expected;
 reg pending;
 (* ramstyle="M9K" *) reg [7:0] expected_ram[0:1535];
 always @(posedge clk)begin
  // Address and data have already been sampled by the packet bus. A bad
  // offset or retired lease poisons this entire page on this same edge.
  // A subsequent lease must overwrite every byte before it can compare.
  if(state==LOAD && snapshot && enabled)
   expected_ram[addr[10:0]]<=din;
  if(compare_read)begin expected<=expected_ram[addr[10:0]];sampled<=din;end
 end
 wire mismatch=pending && expected!=sampled;
 always @(posedge clk)begin
  if(!enabled || (cmd && din==0))begin state<=IDLE;pending<=0;cursor<=0;end
  else begin
   pending<=compare_read;
   if((state!=IDLE && (!admitted || invalidated)) || mismatch)state<=FAIL;
   else if(cmd)begin
    case(state)
     IDLE:if(din[7:2]==6'h08 && din[1]==next_generation[0] && admitted && !invalidated)begin
       region<=din[0];cursor<=0;state<=LOAD;
      end else state<=FAIL;
     LOADED:state<=din==8'h11 ? SEALED:FAIL;
     SEALED:if(din==8'h12)begin cursor<=0;state<=BASE;end else state<=FAIL;
     BASE_OK:if(din==(region?8'd2:8'd1))begin cursor<=0;state<=VRAM;end else state<=FAIL;
     default:state<=FAIL;
    endcase
   end else if(arrived)begin
    if(!addressed || !((state==LOAD && snapshot) || compare_read))state<=FAIL;
    else begin
     cursor<=cursor+1'b1;
     if(cursor==1535)
      case(state)
       LOAD:state<=LOADED;
       BASE:state<=BASE_OK;
       default:state<=OK;
      endcase
    end
   end
  end
 end
 assign status=(!enabled || !admitted || state==FAIL || state==IDLE || mismatch || invalidated)?8'd2:
               state==BASE_OK && !pending ? 8'd3 : state==OK && !pending ? 8'd1 : 8'd0;
endmodule
