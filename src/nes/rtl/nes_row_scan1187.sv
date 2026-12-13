// SPDX-License-Identifier: MIT
// Scans one inactive map against the last acknowledged maps. Raw cells,
// raster placement and accepted CHR bindings have no input from the ARM journal.
// Fixed bounded profile: ordinary BG slots 1..255, epoch 0, no CHR exceptions.
module nes_row_scan1187(
 input wire clk,reset,stop,start,cold,bank,
 input wire [5:0] groups,
 output wire [4:0] group_id,input wire [5:0] first_column,
 output wire [10:0] cell_index,input wire [15:0] cell_word,
 output reg request,input wire grant,output reg [15:0] address,input wire [7:0] data,
 output reg valid,output reg [11:0] offset,output reg [7:0] value,input wire take,
 output reg done,bad,output wire busy);
 localparam IDLE=0,GROUP=1,CELL=2,LOOK=3,INVLO=4,INVHI=5,FRONTLO=6,FRONTHI=7,
            OLDLO=8,OLDHI=9,LOW=10,HIGH=11,ADVANCE=12;
 reg [3:0] state;reg [10:0] word_index;
 reg [13:0] tag;reg [1:0] attr;reg [7:0] slot;
 reg [15:0] expected_word,old_word;
 wire [5:0] col={word_index[10],word_index[4:0]};
 wire [5:0] lane=col-first_column;
 assign group_id=word_index[9:5];
 assign cell_index={group_id,5'b0}+{6'b0,group_id}+{5'b0,lane};
 assign busy=state!=IDLE;
 always @*begin
   request=1;address=0;
   case(state)
     // Two 16KiB forward dictionaries, then two 512-byte inverse dictionaries.
     LOOK:address={1'b0,bank,tag};
     INVLO,INVHI:address={6'b100000,bank,slot,state==INVHI};
     FRONTLO,FRONTHI:address={3'b101,!bank,word_index,state==FRONTHI};
     OLDLO,OLDHI:address={3'b101,bank,word_index,state==OLDHI};
     default:request=0;
   endcase
 end
 always @(posedge clk)begin
   if(reset || stop)begin state<=IDLE;valid<=0;done<=0;bad<=0;end
   else begin
     done<=0;
     case(state)
       IDLE:if(start)begin state<=GROUP;word_index<=0;valid<=0;bad<=0;end
       GROUP:state<=CELL;
       CELL:if(group_id<groups && lane<=32)begin
         tag<=cell_word[13:0];attr<=cell_word[15:14];state<=LOOK;
       end else if(cold)begin expected_word<=0;state<=OLDLO;end
       else state<=FRONTLO;
       LOOK:if(grant)begin slot<=data;state<=INVLO;if(data==0)bad<=1;end
       INVLO:if(grant)begin if(tag[7:0]!=data)bad<=1;state<=INVHI;end
       INVHI:if(grant)begin
         if(data!={2'b10,tag[13:8]})bad<=1;
         expected_word<={4'b0010,attr,2'b00,slot};state<=OLDLO;
       end
       FRONTLO:if(grant)begin expected_word[7:0]<=data;state<=FRONTHI;end
       FRONTHI:if(grant)begin expected_word[15:8]<=data;state<=OLDLO;end
       OLDLO:if(grant)begin old_word[7:0]<=data;state<=OLDHI;end
       OLDHI:if(grant)begin old_word[15:8]<=data;state<=LOW;end
       LOW:if(!valid)begin
         if(cold || expected_word[7:0]!=old_word[7:0])begin
           offset<={word_index,1'b0};value<=expected_word[7:0];valid<=1;
         end else state<=HIGH;
       end else if(take)begin valid<=0;state<=HIGH;end
       HIGH:if(!valid)begin
         if(cold || expected_word[15:8]!=old_word[15:8])begin
           offset<={word_index,1'b1};value<=expected_word[15:8];valid<=1;
         end else state<=ADVANCE;
       end else if(take)begin valid<=0;state<=ADVANCE;end
       ADVANCE:if(&word_index)begin done<=1;state<=IDLE;end
               else begin word_index<=word_index+1'b1;state<=GROUP;end
       default:begin bad<=1;state<=IDLE;end
     endcase
   end
 end
endmodule
