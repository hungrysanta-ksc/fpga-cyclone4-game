// SPDX-License-Identifier: MIT
// E0 flags[5:4] = waiting for SNES, waiting for ARM, empty fence.
// The marker occupies the last two formerly dummy MOSI bytes. No state
// transition on the leading edge, a partial command or a stale snapshot.
reg mark_hi,mark_ok;
assign abandon_hold=restart==1 || restart==2;
always @(posedge clk or posedge reset)begin
 if(reset)begin restart<=0;mark_hi<=0;mark_ok<=0;end
 else begin
  if(ss[1])begin mark_hi<=0;mark_ok<=0;end
  else if(byte_step && command==8'he0)begin
   if(byte_count==18)mark_hi<=incoming==8'ha5;
   if(byte_count==19)mark_ok<=mark_hi && incoming==8'h5a;
  end
  if(abandon)restart<=1;
  else if(enable && !stop && !fault)case(restart)
   1:if(stop_read)restart<=2;
   2:if(ss[1] && !prev_ss && command==8'he0 && byte_count==20 &&
        bit_count==0 && snapshot[133:132]==2 && mark_ok)restart<=3;
   3:if(empty_read)restart<=0;
   default:restart<=0;
  endcase
 end
end