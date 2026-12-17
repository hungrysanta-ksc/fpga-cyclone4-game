// SPDX-License-Identifier: MIT
// Read the captured map twice while the capture lease is live. After release,
// only the frozen journals may be read. The RAM port commits on checked ACK.
module nes_capture_delta1185(
 input wire clk, reset, stop, start, base_valid, grant,
 input wire [15:0] generation,ack_generation,
 // Retirement pulse from the endpoint after checking the complete ACK identity.
 input wire final_ack,
 // Assert only after the full-update path checked all 4096 bytes and final ACK.
 input wire full_restore_commit,
 output wire [12:0] history_address,
 output wire history_write, history_committing,
 output wire [7:0] history_write_data,
 output wire request, output wire [11:0] address,
 input wire [7:0] current_data, history_data,
 output reg released, ready, full_required,
 output reg [7:0] count,
 input wire [10:0] window_address,
 output wire [7:0] window_data,
 output wire [19:0] change, expected
);
 reg busy,reverse_pass,draining,pending,return_reverse,return_last;
 reg [11:0] returned_address;
 reg [15:0] owner,base_owner;
 reg committing;
 reg [1:0] valid;
 reg [15:0] bank_generation[0:1];
 reg [6:0] commit_index;
 wire [6:0] index=committing ? commit_index : window_address[7:1];
 wire base_ok=base_valid && valid[generation[0]] &&
              bank_generation[generation[0]]==generation-16'd2;
 assign history_committing=committing;
 assign history_write=committing && grant && !reset && !stop;
 assign history_address={owner[0],committing?change[19:8]:address};
 assign history_write_data=change[7:0];
 reg [11:0] offset;
 reg [7:0] backward_count;
 reg overflow;
 reg [19:0] changes[0:127], expectations[0:127];
 assign request=busy && !draining && !stop && !reset;
 assign address=reverse_pass ? ~offset : offset;
 assign change=changes[index];
 assign expected=expectations[count[6:0]-7'd1-index];
 wire differs=current_data!=history_data;
 reg [7:0] read_data;
 assign window_data=stop || reset ? 8'h00 : read_data;
 always @(posedge clk)begin
  if(window_address[10])begin
   case(window_address[9:0])
    0:read_data<=!ready || committing ? 8'd0 : full_required ? 8'd2 : 8'd1;
    1:read_data<=count;
    2:read_data<=owner[7:0];3:read_data<=owner[15:8];
    4:read_data<=base_owner[7:0];5:read_data<=base_owner[15:8];
    default:read_data<=0;
   endcase
  end else if(!ready || committing || full_required || {1'b0,index}>=count)read_data<=0;
  else case(window_address[9:8])
   0:read_data<=window_address[0]?{4'b0,change[19:16]}:change[15:8];
   1:read_data<=window_address[0]?{4'b0,expected[19:16]}:expected[15:8];
   2:read_data<=change[7:0];
   3:read_data<=expected[7:0];
  endcase
 end
 always @(posedge clk)begin
  released<=0;
  if(reset || stop)begin
   valid<=0;committing<=0;busy<=0;pending<=0;draining<=0;ready<=0;full_required<=1;count<=0;backward_count<=0;overflow<=0;
  end else if(committing)begin
   if(grant)begin
    if({1'b0,commit_index}+8'd1==count)begin
     committing<=0;ready<=0;valid[owner[0]]<=1;bank_generation[owner[0]]<=owner;
    end else commit_index<=commit_index+1'b1;
   end
  end else if(full_restore_commit && final_ack && !busy && (!ready || ack_generation==owner))begin
   valid[ack_generation[0]]<=1;bank_generation[ack_generation[0]]<=ack_generation;ready<=0;
  end else if(ready)begin
   if(final_ack && ack_generation==owner && !full_required)begin
    if(count==0)begin
     bank_generation[owner[0]]<=owner;valid[owner[0]]<=1;ready<=0;
    end else begin
     valid[owner[0]]<=0;committing<=1;commit_index<=0;
    end
   end
  end else if(start && !busy)begin
   owner<=generation;base_owner<=bank_generation[generation[0]];pending<=0;draining<=0;
   busy<=1;ready<=0;reverse_pass<=0;offset<=0;count<=0;backward_count<=0;
   overflow<=!base_ok;full_required<=!base_ok;
  end else if(busy)begin
   pending<=request && grant;
   if(request && grant)begin
    returned_address<=address;return_reverse<=reverse_pass;return_last<=reverse_pass && (&offset);
    offset<=offset+1'b1;
    if(&offset)begin
     if(reverse_pass)draining<=1;
     else reverse_pass<=1;
    end
   end
   if(pending)begin
    if(differs)begin
     if(return_reverse)begin
      if(backward_count<128)begin
       expectations[backward_count[6:0]]<={returned_address,current_data};
       backward_count<=backward_count+1'b1;
      end else overflow<=1;
     end else if(count<128)begin
      changes[count[6:0]]<={returned_address,current_data};count<=count+1'b1;
     end else overflow<=1;
    end
    if(return_last)begin
      busy<=0;released<=1;ready<=1;
      full_required<=overflow || (differs && backward_count==128) ||
                     count!=backward_count+{7'd0,differs};
    end
   end
  end
 end
endmodule
