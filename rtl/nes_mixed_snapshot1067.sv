// SPDX-License-Identifier: MIT
// The live CHR RAM has a synchronous scan port. Copy its stable contents into
// a single-port M9K, then hold that image until the matching frame retires.
module nes_mixed_snapshot1067 #(parameter WIDTH=11, BASE=18'h20000)(
 input wire clk,reset,changed,start,collecting,discard,retire,
 input wire [15:0] start_gen,retire_gen,
 output wire can_start,output reg conflict,output wire [12:0] scan_addr,
 input wire [7:0] scan_data,input wire read_req,cancel,input wire [17:0] read_addr,
 input wire [15:0] read_gen,output wire ready,idle,output reg response,error,
 output wire [7:0] data,output reg [17:0] reply_addr,output reg [15:0] reply_gen,
 output reg frame_unchanged
);
 reg [WIDTH-1:0] scan,prior;
 reg copying,valid_scan,clean,held,modified,after_capture;
 reg [15:0] owner;
 assign scan_addr={{(13-WIDTH){1'b0}},scan};
 assign can_start=!reset && !held && clean && !changed;
 assign ready=!reset && held && !cancel && !discard && !retire && !response;
 assign idle=!response;
 wire accept=read_req && ready;
 wire valid_key=read_gen==owner && read_addr[17:WIDTH]==(BASE>>WIDTH);
 (* ramstyle="M9K" *) reg [7:0] shadow[0:(1<<WIDTH)-1];
 reg [7:0] q;
 wire write_byte=copying && valid_scan && !held && !changed && !reset;
 wire [WIDTH-1:0] address=write_byte ? prior : read_addr[WIDTH-1:0];
 always @(posedge clk)begin
   if(write_byte)shadow[address]<=scan_data;
   q<=shadow[address];
 end
 assign data=q;
 always @(posedge clk)begin
   if(reset)begin
     scan<=0;prior<=0;valid_scan<=0;copying<=1;clean<=0;held<=0;owner<=0;
     conflict<=0;modified<=1;after_capture<=0;frame_unchanged<=0;
     response<=0;error<=0;reply_addr<=0;reply_gen<=0;
   end else begin
     response<=accept;
     error<=accept && !valid_key;
     if(accept)begin reply_addr<=read_addr;reply_gen<=read_gen;end
     if(changed)begin
       clean<=0;modified<=1;
       if(held)begin
         after_capture<=1;
         if(collecting)conflict<=1;
       end
     end
     if(!held)begin
       if(changed)begin scan<=0;copying<=1;valid_scan<=0;end
       else if(copying)begin
         prior<=scan;scan<=scan+1'b1;valid_scan<=1;
         if(valid_scan && (&prior))begin copying<=0;clean<=1;valid_scan<=0;end
       end
     end
     if(start && can_start)begin
       held<=1;owner<=start_gen;conflict<=0;after_capture<=0;frame_unchanged<=!modified;
     end
     if(discard || (held && retire && retire_gen==owner))begin
       held<=0;conflict<=0;
       modified<=discard || after_capture || changed;
       if(!clean || changed)begin copying<=1;valid_scan<=0;scan<=0;end
     end
   end
 end
endmodule
