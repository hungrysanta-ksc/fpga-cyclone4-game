module nes_chr_snapshot (
 input wire clk, reset, changed, start, collecting, discard, retire,
 input wire [5:0] changed_group,output wire fine_receipt,
 input wire [15:0] start_gen, retire_gen,
 output wire frame_unchanged,output wire [7:0] clean_pages, output wire can_start, output reg conflict,
 output wire [12:0] scan_addr, input wire [7:0] scan_data,
 input wire read_req, cancel, input wire [17:0] read_addr,
 input wire [15:0] read_gen, output wire ready, idle,
 output reg response, error, output wire [7:0] data,
 output reg [17:0] reply_addr, output reg [15:0] reply_gen,
 output reg held,input wire stable,invalid
);
 reg [15:0] owner;
 assign clean_pages=0;
 assign frame_unchanged=0;
 assign fine_receipt=0;
 assign can_start=!reset && !held && stable;
 assign idle=!response;
 assign ready=!reset && !cancel && held && idle;
 assign scan_addr=read_addr[12:0];
 assign data=scan_data;
 always @(posedge clk)begin
   if(reset)begin
     held<=0;owner<=0;conflict<=0;response<=0;error<=0;reply_addr<=0;reply_gen<=0;
   end else begin
     response<=0;error<=0;
     if(held && collecting && invalid)conflict<=1;
     if(start && can_start)begin held<=1;owner<=start_gen;conflict<=0;end
     if(discard || (retire && retire_gen==owner))begin held<=0;conflict<=0;end
     if(read_req && ready)begin
       reply_addr<=read_addr;reply_gen<=read_gen;
       response<=1;error<=read_gen!=owner || |read_addr[17:13];
     end
   end
 end
endmodule
