// SPDX-License-Identifier: MIT
// Scratch rows belong to the current capture. Both committed maps live
// off chip. A bound excludes stale SRAM after reset/STOP. It grows only
// at final ACK and includes untouched rows inherited from the visible map.
module nes_history1211(
 input wire clk,reset_job,running,alive,rejected,map_put,target,ack,
 input wire [11:0] pos,input wire [5:0] rows_ready,x,
 input wire [10:0] word_at,input wire [15:0] value,
 input wire reverse_sample,request,offer,room,row_ready,
 output wire grant,bad,output wire [7:0] current_byte,previous_byte,
 output wire hreq,hwe,output wire [12:0] haddr,output wire [7:0] hdata,
 input wire hdone,input wire [7:0] hrdata
);
 (* ramstyle="M9K" *) reg [9:0] scratch[0:511];
 reg [5:0] beginning[0:7];
 reg [9:0] cell_q;
 reg high_q,hit_q;
 reg [1:0] checked_attr;
 wire [5:0] col={word_at[10],word_at[4:0]};
 wire [5:0] row={1'b0,pos[11:7]};
 wire [5:0] distance=pos[6:1]-beginning[row[2:0]];
 wire [5:0] expected_col=beginning[rows_ready[2:0]]+x;
 wire hit=row<rows_ready && distance<=32;
 wire bad_input=rows_ready>=32 || rows_ready>=row+6'd8 ||
                (x!=0 && col!=expected_col) ||
                {value[15:12],value[9:8]}!=6'b001000 || value[7:0]==0;
 assign bad=(map_put && bad_input) ||
            (reverse_sample && !high_q && hit_q && cell_q[9:8]!=checked_attr);

 reg [5:0] extent,older;
 reg [7:0] visible,prior;
 reg have_visible;
 // Both scans reload committed bytes. OFFER stalls on a full ring or
 // until the inactive write has actually finished. A cold zero outside
 // both extents is still checked and sent in the full 4096-byte stream.
 wire parent=row<extent;
 wire need_visible=parent && !hit && !have_visible;
 wire need_prior=row<older;
 wire backed=parent || row<rows_ready;
 wire reading=request && row_ready && (need_visible || need_prior);
 assign hwe=offer && room && backed;
 assign hreq=alive && !rejected && (reading || hwe);
 assign haddr={target^(request && need_visible),pos};
 assign hdata=current_byte;
 assign grant=row_ready && (request ? (!reading || (hdone && !need_visible)) :
                                      (!backed || hdone));
 assign previous_byte=prior;
 assign current_byte=hit_q ? (high_q ? {4'b0010,cell_q[9:8],2'd0}:cell_q[7:0]) : visible;
 always @(posedge clk)begin
   if(reset_job)begin extent<=0;older<=0;have_visible<=0;end
   else begin
     if(ack)begin
       older<=extent;
       if(rows_ready>extent)extent<=rows_ready;
     end
     if(request && row_ready)begin
       if(!parent)visible<=0;
       if(need_visible && hdone)begin visible<=hrdata;have_visible<=1;end
       if(grant)begin prior<=need_prior?hrdata:8'd0;have_visible<=0;end
     end
   end
   if(running && map_put && alive && !rejected && !reset_job)begin
     if(x==0)beginning[rows_ready[2:0]]<=col;
     scratch[{rows_ready[2:0],col}]<={value[11:10],value[7:0]};
   end
   cell_q<=scratch[{row[2:0],pos[6:1]}];
   hit_q<=hit;
   high_q<=pos[0];
   if(reverse_sample && high_q)checked_attr<=cell_q[9:8];
 end
endmodule
