// SPDX-License-Identifier: MIT
// Warm identity-CHR pilot. Cache writes are speculative until display ACK.
// Abort invalidates the namespace: only reset + a full seed can resume.
module nes_side1177(
 input wire clk,reset,stop,seed,begin_frame,row_valid,late_change,seal,ack,
 input wire [22:0] seed_word,input wire [15:0] generation,ack_generation,
 input wire [31:0] seed_serial,input wire seed_active,
 input wire [167:0] template_scroll,
 input wire [7:0] y,input wire [8:0] x,input wire [2:0] fine,
 input wire [5:0] group_count,input wire changed,patch,invalid,
 input wire [7:0] count,output reg [4:0] record_addr,input wire [48:0] record_data,
 output reg write_byte,output reg [7:0] addr,value,
 output reg issue,output reg [6:0] slot,output reg [20:0] key,
 output wire ready,approved,output reg fault
);
 localparam IDLE=0,WAIT_ROW=1,FETCH=2,TEST=3,LOOK=4,MATCH=5,PUT=6,
            NEXT_OBJ=7,PAD=8,TAIL=9,DONE=10,WAIT_ACK=11,LIST_READ=12,LIST_SEND=13;
 reg [3:0] state;
 (* ramstyle="M9K" *) reg [23:0] cache [0:127];
 reg [23:0] read_word;
 reg [7:0] used;
 reg [6:0] probe;
 reg [31:0] serial,obj;
 reg active;
 reg [15:0] held;
 reg [167:0] scroll;
 reg [2:0] rank;
 reg [4:0] size;
 reg [7:0] line_no,patches;
 reg [1:0] run;
 reg [6:0] remain;
 reg [48:0] item;
 reg [7:0] pos;
 wire alive=!reset&&!stop&&!fault;
 wire live=state!=IDLE;
 wire [8:0] actual_x=patch?0:x;
 wire [9:0] actual_y=patch?10'(patches-y-10'd1):
       10'(({4'b0,group_count}+changed-10'd1)*8+fine-y-1);
 wire [39:0] current=40'(scroll>>(40*run));
 wire [20:0] wanted={item[45:38],item[12:0]};
 wire hit=read_word[20:0]==wanted;
 wire append=probe==used;
 wire needs_tile=append||!read_word[active?21:22];
 wire update=alive&&state==MATCH&&(hit||append)&&needs_tile;
 wire [7:0] attr=item[37:30];
 wire [7:0] packed_attr={attr[7:6],1'b1,!attr[5],1'b0,attr[1:0],1'b0};
 assign ready=alive&&(state==DONE||state==WAIT_ACK);
 assign approved=alive&&state==WAIT_ACK;
 always @(posedge clk)begin
  read_word<=cache[probe];
  if(alive&&seed&&!live&&used<128)cache[used[6:0]]<={1'b0,seed_word};
  else if(update)cache[probe]<={1'b1,(append?2'b0:read_word[22:21])|(active?2'b01:2'b10),wanted};
  else if(alive&&state==LIST_SEND&&read_word[23])cache[probe]<={1'b0,read_word[22:0]};
 end
 always @(posedge clk)begin
  write_byte<=0;issue<=0;
  if(reset||stop)begin
   state<=IDLE;used<=0;fault<=!reset;serial<=seed_serial;active<=seed_active;
   probe<=0;record_addr<=0;line_no<=0;
  end else if(!fault)begin
   if((live&&(generation!=held||late_change))||(ack&&!approved)||(seed&&live)||
      (begin_frame&&live)||(seal&&!ready)||(row_valid&&(!live||state==WAIT_ACK)))fault<=1;
   if(row_valid)begin
    if(y!=line_no||y>=224||invalid||count>28||(y>169&&count!=size))fault<=1;
    line_no<=line_no+1'b1;
    if(patch)patches<=patches+1'b1;
    if(y==0)begin
     if(patch||current[39:24]!=actual_y||!scroll[7:0]||!scroll[47:40]||
        !scroll[87:80]||!scroll[127:120]||scroll[167:160]!=0)fault<=1;
     scroll[23:8]<={7'b0,x};scroll[63:48]<={7'b0,x};
    end else if(current[23:8]!=actual_x||current[39:24]!=actual_y)fault<=1;
    if(remain==1)begin
     if(run==3)begin if(y!=223)fault<=1;remain<=0;end
     else begin run<=run+1'b1;remain<=7'(scroll>>(40*(run+1'b1)));end
    end else remain<=remain-1'b1;
   end
   case(state)
    IDLE:if(seed)begin
     if(used>=128||begin_frame)fault<=1;else used<=used+1'b1;
    end else if(begin_frame)begin
     if(serial<2||serial==32'hffffffff||template_scroll[7]||template_scroll[47]||
        template_scroll[87]||template_scroll[127])fault<=1;
     held<=generation;scroll<=template_scroll;run<=0;remain<=template_scroll[6:0];
     line_no<=0;patches<=0;state<=WAIT_ROW;
    end
    WAIT_ROW:if(row_valid&&y==169)begin
     if(count==0||count>28)fault<=1;
     size<=count[4:0];record_addr<=0;rank<=0;pos<=0;state<=FETCH;
    end
    FETCH:state<=TEST;
    TEST:if(record_data[48:46]!=rank)state<=NEXT_OBJ;
    else begin
     if(!record_data[45:38]||record_data[21:13]>162)fault<=1;
     item<=record_data;probe<=0;state<=LOOK;
    end
    LOOK:state<=MATCH;
    MATCH:if(append||hit)begin
     if(append)used<=used+1'b1;

     obj<={packed_attr,1'b0,probe,item[20:13],item[29:22]};state<=PUT;
    end else if(probe==127)fault<=1;
    else begin probe<=probe+1'b1;state<=LOOK;end
    PUT:begin
     write_byte<=1;addr<=pos;value<=obj[7:0];pos<=pos+1'b1;obj<=obj>>8;
     if(pos[1:0]==3)state<=NEXT_OBJ;
    end
    NEXT_OBJ:if(record_addr==size-1)begin
     record_addr<=0;
     if(rank==7)state<=PAD;
     else begin rank<=rank+1'b1;state<=FETCH;end
    end else begin record_addr<=record_addr+1'b1;state<=FETCH;end
    PAD:if(pos==112)state<=TAIL;
    else begin
     write_byte<=1;addr<=pos;value<=pos[1:0]==1?240:0;pos<=pos+1'b1;
    end
    TAIL:begin
     write_byte<=1;addr<=pos;pos<=pos+1'b1;
     value<=pos<116?8'((serial-1'b1)>>(8*(pos-112))):8'(scroll>>(8*(pos-116)));
     if(pos==136)begin probe<=0;state<=LIST_READ;end
    end
    LIST_READ:state<=LIST_SEND;
    LIST_SEND:begin
     issue<=read_word[23];slot<=probe;key<=read_word[20:0];
     if({1'b0,probe}+8'd1==used)state<=DONE;
     else begin probe<=probe+1'b1;state<=LIST_READ;end
    end
    DONE:if(seal)begin
     if(line_no!=224||remain!=0||run!=3||row_valid)fault<=1;
     else state<=WAIT_ACK;
    end
    WAIT_ACK:if(ack)begin
     if(ack_generation!=held||seal)fault<=1;
     else begin serial<=serial+1'b1;active<=!active;state<=IDLE;end
    end
    default:fault<=1;
   endcase
  end
 end
endmodule
