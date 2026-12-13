// SPDX-License-Identifier: MIT
// Independent history masks are derived from SRAM values. ARM dirty bits never
// enter this scanner. A reset or a full re-seed treats all 64 spans as dirty.
module nes_row_scan1188(
 input wire clk,reset,stop,start,bank,full_seed,commit_mask,
 input wire [5:0] groups,first_column,
 output wire [4:0] group_id,output wire [10:0] cell_index,output wire cell_want,
 input wire cell_ready,cell_error,input wire [15:0] cell_word,
 output wire last_cell,output reg cells_closed,
 output reg request,input wire grant,output reg [15:0] address,input wire [7:0] data,
 output reg valid,output reg [11:0] offset,output reg [7:0] value,input wire take,
 output reg done,bad);
 localparam IDLE=0,WORD=1,CELL=2,LOOK=3,INVLO=4,INVHI=5,FRONTLO=6,
            FRONTHI=7,OLDLO=8,OLDHI=9,LOW=10,HIGH=11,ADVANCE=12;
 reg [3:0] state;
 reg [10:0] cursor;
 wire [5:0] col=cursor[5:0];
 assign group_id=cursor[10:6];
 wire [5:0] lane=col-first_column;
 assign cell_index={group_id,5'd0}+group_id+lane;
 wire [10:0] index={col[5],group_id,col[4:0]};
 wire [5:0] span=index[10:5];
 reg [5:0] group_count;
 reg [63:0] previous_mask,pending_mask;
 reg visible;reg [13:0] tag;reg [1:0] attr;reg [7:0] slot,front_lo;
 reg [15:0] expected_word,old_word;
 assign cell_want=state==CELL;
 assign last_cell=cell_want && cell_ready && !cell_error && group_id+6'd1==group_count &&
                  col==(first_column[5]?6'd63:{1'b1,first_column[4:0]});
 always @*begin
   request=1;address=0;
   case(state)
     LOOK:address={1'b0,bank,tag};
     INVLO,INVHI:address={6'b100000,bank,slot,state==INVHI};
     FRONTLO,FRONTHI:address={3'b101,!bank,index,state==FRONTHI};
     OLDLO,OLDHI:address={3'b101,bank,index,state==OLDHI};
     default:request=0;
   endcase
 end
 always @(posedge clk)begin
   if(reset || stop)begin state<=IDLE;valid<=0;done<=0;bad<=0;cells_closed<=0;end
   else begin
     done<=0;
     case(state)
       IDLE:if(start)begin state<=WORD;cursor<=0;group_count<=groups;
         bad<=0;cells_closed<=0;pending_mask<=0;valid<=0;end
       WORD:begin
         if(!cells_closed && group_id<group_count && lane<=32)begin visible<=1;state<=CELL;end
         else begin visible<=0;state<=previous_mask[span]?FRONTLO:ADVANCE;end
       end
       CELL:if(cell_ready)begin
         tag<=cell_word[13:0];attr<=cell_word[15:14];if(last_cell)cells_closed<=1;
         if(cell_error)bad<=1;state<=LOOK;
       end
       LOOK:if(grant)begin slot<=data;if(data==0)bad<=1;state<=INVLO;end
       INVLO:if(grant)begin if(data!=tag[7:0])bad<=1;state<=INVHI;end
       INVHI:if(grant)begin
         if(data!={2'b10,tag[13:8]})bad<=1;
         expected_word<={4'b0010,attr,2'b00,slot};
         state<=previous_mask[span] && !pending_mask[span]?FRONTLO:OLDLO;
       end
       FRONTLO:if(grant)begin front_lo<=data;state<=FRONTHI;end
       FRONTHI:if(grant)begin
         if(!visible)expected_word<={data,front_lo};
         else if(expected_word!={data,front_lo})pending_mask[span]<=1;
         state<=OLDLO;
       end
       OLDLO:if(grant)begin old_word[7:0]<=data;state<=OLDHI;end
       OLDHI:if(grant)begin
         old_word[15:8]<=data;
         if(visible && !previous_mask[span] && expected_word!={data,old_word[7:0]})pending_mask[span]<=1;
         state<=LOW;
       end
       LOW:if(!valid)begin
         if(expected_word[7:0]!=old_word[7:0])begin offset<={index,1'b0};value<=expected_word[7:0];valid<=1;end
         else state<=HIGH;
       end else if(take)begin valid<=0;state<=HIGH;end
       HIGH:if(!valid)begin
         if(expected_word[15:8]!=old_word[15:8])begin offset<={index,1'b1};value<=expected_word[15:8];valid<=1;end
         else state<=ADVANCE;
       end else if(take)begin valid<=0;state<=ADVANCE;end
       ADVANCE:if(&cursor)begin done<=1;state<=IDLE;end else begin cursor<=cursor+1'b1;state<=WORD;end
       default:begin bad<=1;state<=IDLE;end
     endcase
   end
   if(reset || full_seed)previous_mask<=~64'd0;
   else if(commit_mask)previous_mask<=pending_mask;
 end
endmodule
