// SPDX-License-Identifier: MIT
// 32 KiB CHR RAM in the upper bank of the cartridge SRAM. All controls
// are in the NES domain. A PPU access takes four master clocks. A tile
// reader may borrow only an idle dot, and returns the bus before dot end.
module nes_chr_jump1098(
 input wire clk, reset, paused, first, rendering, live_read, live_write,
 input wire [14:0] live_address, input wire [7:0] live_data,
 input wire [24:0] state_address,input wire state_write,input wire [7:0] state_data,
 input wire start, finish, discard, retire, input wire [15:0] generation, retire_gen,
 input wire req,cancel,input wire [17:0] addr,input wire [15:0] gen,
 output wire ready,idle,output reg response,error,output reg [7:0] data,
 output reg [17:0] reply_addr,output reg [15:0] reply_gen,
 output wire can_start,blocked,output reg conflict,cleared,unchanged,
 output wire [18:0] ram_addr,output wire oe_n,we_n,drive,
 output wire [7:0] out_data,input wire [7:0] ram_q
);
 reg [14:0] cursor,write_addr;
 reg [7:0] value;
 reg [1:0] phase,reading;
 reg held,sealed,rendered,dirty;
 reg [15:0] owner;
 wire restore=paused && state_write && state_address[24:15]==10'h040;
 wire release_owner=discard || (retire && owner==retire_gen);
 // A post-capture write parks only the CPU/PPU counters on tick one.
 // The tile reader, queue, transport, retirement and STOP remain clocked.
 assign blocked=held && sealed && !paused && live_write && first && !reset;
 wire store=restore || (!paused && live_write && first && !blocked);
 assign can_start=cleared && !held && !paused && phase==0;
 assign idle=!reading && !response;
 assign ready=first && !paused && held && sealed && !conflict && !release_owner &&
              !live_read && !reset && !cancel && phase==0 && idle;
 // Register both bus enables. A binary 3 -> 0 phase transition must not
 // create a spurious write pulse when the address mux returns to reads.
 reg writing,pulse;
 assign drive=writing;
 assign we_n=!pulse;
 assign oe_n=!cleared || writing;
 always @(posedge clk or posedge reset)begin
  if(reset)begin writing<=0;pulse<=0;end
  else begin
   writing<=phase==0 ? (!cleared || store) : phase!=3;
   pulse<=phase==1;
  end
 end
 assign ram_addr={4'hf,drive ? write_addr : paused ? state_address[14:0] :
                              reading!=0 ? reply_addr[14:0] : live_address};
 assign out_data=value;
 always @(posedge clk or posedge reset) begin
  if(reset)begin phase<=0;cursor<=0;cleared<=0;write_addr<=0;value<=0;end
  else if(phase==0)begin
   if(!cleared || store)begin
    write_addr<=!cleared ? cursor : restore ? state_address[14:0] : live_address;
    value<=!cleared ? 8'd0 : restore ? state_data : live_data;
    phase<=1;
   end
  end else begin
   phase<=phase+1'b1;
   if(phase==3 && !cleared)begin cursor<=cursor+1'b1;cleared<=&cursor;end
  end
 end
 always @(posedge clk)begin
  if(reset || !cleared)begin
   held<=0;sealed<=0;owner<=0;conflict<=0;rendered<=0;dirty<=1;unchanged<=0;
  end else begin
   if(start && can_start)begin
    owner<=generation;held<=1;sealed<=0;rendered<=rendering;
    conflict<=store && rendering;unchanged<=!dirty && !store;
   end
   if(held && !sealed)begin
    rendered<=rendered || rendering;
    if(store && (rendering || rendered))conflict<=1;
    if(finish)sealed<=1;
   end
   if(held && release_owner)begin
    held<=0;sealed<=0;conflict<=0;
    if(!discard && sealed && !conflict)dirty<=0;
   end
   if(store)begin dirty<=1;unchanged<=0;end
  end
 end
 always @(posedge clk)begin
  if(reset || !cleared || cancel || release_owner || paused)begin
   reading<=0;response<=0;error<=0;reply_addr<=0;reply_gen<=0;data<=0;
  end else begin
   response<=0;error<=0;
   if(req && ready)begin
    reply_addr<=addr;reply_gen<=gen;
    if(gen!=owner || |addr[17:15])begin error<=1;response<=1;end
    else reading<=2;
   end else if(reading!=0)begin
    reading<=reading-1'b1;
    if(reading==1)begin data<=ram_q;response<=1;end
   end
  end
 end
endmodule
