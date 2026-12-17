// SPDX-License-Identifier: MIT
// 33 consecutive cells, modulo 64, per completed pair of horizontal rows.
// Keep only eight in-flight rows. A missed slot is a rejected generation,
// never permission to replace a row still needed by the reverse pass.
module nes_rows1208(
 input wire clk,reset_job,clear_done,running,alive,rejected,map_put,target,
 input wire [11:0] clear_at,pos,
 input wire [5:0] rows_ready,x,
 input wire [10:0] word_at,input wire [15:0] value,
 input wire reverse_sample,
 output wire bad,output wire [7:0] current_byte,previous_byte
);
 (* ramstyle="M9K" *) reg [9:0] scratch[0:511];
 (* ramstyle="M9K" *) reg [19:0] banks[0:2047];
 reg [5:0] beginning[0:7];
 reg [9:0] cell_q;
 reg [19:0] pair_q;
 reg hit_q,high_q;
 reg [1:0] checked_attr;
 wire [5:0] col={word_at[10],word_at[4:0]};
 wire [5:0] row={1'b0,pos[11:7]};
 wire [5:0] distance=pos[6:1]-beginning[row[2:0]];
 wire [5:0] expected_col=beginning[rows_ready[2:0]]+x;
 wire [9:0] visible=target?pair_q[9:0]:pair_q[19:10];
 wire [9:0] prior=target?pair_q[19:10]:pair_q[9:0];
 wire [9:0] candidate=hit_q?cell_q:visible;
 // Slot zero is reserved. Unwritten cells have zero in both bytes.
 function automatic [7:0] expand(input [9:0] v,input lane);
   expand=lane?{2'd0,|v[7:0],1'b0,v[9:8],2'd0}:v[7:0];
 endfunction
 assign current_byte=expand(candidate,high_q);
 assign previous_byte=expand(prior,high_q);
 wire bad_input=rows_ready>=32 || rows_ready>=row+6'd8 ||
                (x!=0 && col!=expected_col) ||
                {value[15:12],value[9:8]}!=6'b001000 || value[7:0]==0;
 assign bad=(map_put && bad_input) ||
            (reverse_sample && !high_q && candidate[9:8]!=checked_attr);
 wire replace_word=reverse_sample && !high_q && alive && !rejected && !reset_job;
 wire [19:0] merged=target?{candidate,visible}:{visible,candidate};
 always @(posedge clk)begin
   if(running && map_put && alive && !rejected && !reset_job)begin
     if(x==0)beginning[rows_ready[2:0]]<=col;
     scratch[{rows_ready[2:0],col}]<={value[11:10],value[7:0]};
   end
   cell_q<=scratch[{row[2:0],pos[6:1]}];
   hit_q<=row<rows_ready && distance<=32;
   high_q<=pos[0];
   pair_q<=banks[pos[11:1]];
   // Reverse scan visits the high byte first. Update a whole word once,
   // after both samples, without disturbing the displayed copy. The target
   // stays invalid until the consumer's final display ACK.
   if(reverse_sample && high_q)checked_attr<=candidate[9:8];
   if(!clear_done || replace_word)
     banks[clear_done?pos[11:1]:clear_at[10:0]]<=clear_done?merged:20'd0;
 end
endmodule
