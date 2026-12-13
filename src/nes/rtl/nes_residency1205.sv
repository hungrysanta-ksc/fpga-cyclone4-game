// SPDX-License-Identifier: MIT
// Filter an ordered, complete stream of required slots. Upstream holds the
// descriptor through done; downstream verifies the physical upload before ACK.
// A stopped/abandoned frame or changed CHR epoch must flush both banks.
module nes_residency1205(
 input wire clk,reset,stop,begin_frame,owned,finish,ack,
 input wire [31:0] ticket,ack_ticket,input wire ack_bank,
 input wire descriptor,canonical,input wire [1:0] kind,
 input wire [9:0] slot,input wire [13:0] tag,input wire [7:0] mask,
 input wire plan_ready,last_byte,
 output wire ready,issue,done,target,waiting,
 output reg fault,active
);
 localparam CLEAR=0,IDLE=1,LOOK=2,LOW=3,HIGH=4,SEND=5,BYTES=6,
            STORE=7,MASK=8,NEXT=9,WAIT_ACK=10;
 reg [3:0] state;
 reg [31:0] owner;
 reg [8:0] wipe;
 // 256 BG keys (upper slot bits distinguish aliases), 128 OBJ keys with
 // an extra word each for the exact row mask. Zero residency means invalid.
 (* ramstyle="M9K" *) reg [17:0] keys[0:511];
 reg [17:0] q,lo;
 reg [1:0] flags;
 wire obj=kind==1;
 wire [8:0] index=obj?{1'b1,slot[6:0],1'b0}:{1'b0,slot[7:0]};
 wire [8:0] addr=state==CLEAR?wipe:index+9'(obj&&(state==LOW||state==MASK));
 wire [15:0] key={slot[9:8],tag};
 wire [17:0] entry=obj?lo:q;
 wire reusable=canonical && (obj || (kind==0 && mask==8'hff));
 wire same=reusable && key==entry[15:0] && (!obj || q[7:0]==mask);
 wire [1:0] destination=active?2'b01:2'b10;
 wire live=!reset&&!stop&&!fault;
 wire held=live && owned && owner==ticket;
 assign ready=live && state==IDLE;
 assign target=!active;
 assign issue=held && state==SEND;
 assign done=held && state==NEXT;
 assign waiting=live && state==WAIT_ACK;
 always @(posedge clk)begin
   q<=keys[addr];
   if(state==CLEAR || (held && (state==STORE||state==MASK)))
     keys[addr]<=state==CLEAR?18'd0:state==MASK?{10'd0,mask}:{flags,key};
 end
 always @(posedge clk)begin
   if(reset||stop||fault)begin
     state<=CLEAR;wipe<=0;fault<=0;
     if(reset)active<=0;
   end else if(state!=CLEAR && state!=IDLE && state!=WAIT_ACK && !held)fault<=1;
   else case(state)
     CLEAR:begin wipe<=wipe+1'b1;if(&wipe)state<=IDLE;end
     IDLE:if(begin_frame&&owned)begin owner<=ticket;state<=LOOK;end
     LOOK:if(descriptor)begin
       if(finish || kind==3 || (obj && slot>=128) || (kind==2 && slot!=0))fault<=1;
       else state<=LOW;
     end else if(finish)state<=WAIT_ACK;
     LOW,HIGH:if(obj && state==LOW)begin lo<=q;state<=HIGH;end
       else if(same && |(entry[17:16]&destination))state<=NEXT;
       else begin
         flags<=reusable?(destination | (same?entry[17:16]:2'b0)):2'b0;
         state<=SEND;
       end
     SEND:if(plan_ready)state<=BYTES;
     BYTES:if(last_byte)state<=STORE;
     STORE:state<=obj?MASK:NEXT;
     MASK:state<=NEXT;
     NEXT:state<=LOOK;
     WAIT_ACK:if(ack&&ack_ticket==owner&&ack_bank==target)begin active<=target;state<=IDLE;end
     default:fault<=1;
   endcase
 end
endmodule
