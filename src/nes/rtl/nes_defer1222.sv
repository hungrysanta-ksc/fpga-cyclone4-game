// SPDX-License-Identifier: MIT
// One reserved physical pair in the unpublished tile aperture. A second
// miss stays in the directory until both bytes of the first are installed.
// A cache hit never uses the shared return bus or changes its physical key.
module nes_defer1222(
 input wire clk,reset,cancel,miss,accept,respond,
 input wire [17:0] query,
 input wire [10:0] cursor,
 input wire [15:0] pair,
 input wire emitting,
 output wire reserve,advance,request,pending,patch,
 output wire [21:0] address,output wire [10:0] dest,
 output wire [7:0] value
);
 localparam IDLE=0,SKIP=1,LOW=2,HIGH=3,ASK=4,WAIT_ROM=5,PUT_LO=6,PUT_HI=7;
 reg [2:0] phase;
 reg [16:0] key;
 reg [9:0] index;
 reg [15:0] held;
 assign reserve=miss && phase==IDLE && !cancel;
 assign advance=phase==SKIP;
 assign request=phase==ASK;
 assign pending=phase!=IDLE;
 assign address={4'h8,key[16:3],1'b0,key[2:0]};
 assign patch=phase[2:1]==3 && !emitting && !cancel;
 assign dest={index,phase[0]};
 assign value=phase[0] ? held[15:8] : held[7:0];
 always @(posedge clk)begin
   if(reset || cancel)phase<=IDLE;
   else case(phase)
     IDLE:if(reserve)begin
       key<={query[17:4],query[2:0]};
       index<=cursor[10:1];
       phase<=SKIP;
     end
     SKIP:phase<=LOW;
     LOW:if(emitting)phase<=HIGH;
     HIGH:if(emitting)phase<=ASK;
     ASK:if(accept)phase<=WAIT_ROM;
     WAIT_ROM:if(respond)begin held<=pair;phase<=PUT_LO;end
     PUT_LO:if(patch)phase<=PUT_HI;
     PUT_HI:if(patch)phase<=IDLE;
   endcase
 end
endmodule
