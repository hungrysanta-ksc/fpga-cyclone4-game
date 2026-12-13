// SPDX-License-Identifier: MIT
// Warm, immutable 13-bit identity CHR. A single map keeps untouched cells
// from the last displayed frame. Abort poisons it until reset and reseed.
// The owner retains the destination bank's separate comparison history.
module nes_bg1178(
 input wire clk,reset,stop,seed_key,seed_map,seed_active,start,seal,ack,
 input wire [15:0] generation,previous,ack_gen,seed_data,
 input wire [10:0] address,
 input wire row_valid,input wire [4:0] group_id,input wire [5:0] column,
 output reg [5:0] cell_addr,input wire [15:0] cell_data,
 output wire row_ready,prepared,approved,issue,
 output wire [9:0] slot,output wire [12:0] tag,output reg [15:0] map_data,
 output reg fault
);
 localparam INIT=0,IDLE=1,ROW=2,FETCH=3,CELL_IN=4,READ_KEY=5,COMPARE=6,
            LIST=7,OUTPUT_KEY=8,WAIT_SEAL=9,WAIT_ACK=10;
 reg [3:0] state;
 (* ramstyle="M9K" *) reg [15:0] keys[0:1023];
 (* ramstyle="M9K" *) reg [15:0] page[0:2047];
 reg [15:0] word_in,key_q,held,last_gen;
 reg [10:0] used;
 reg [11:0] loaded;
 reg [9:0] probe;
 reg [4:0] group_no;
 reg [5:0] x;
 reg active;
 wire alive=!stop&&!reset&&!fault;
 wire running=state!=INIT && state!=IDLE;
 wire valid=alive&&(!running||generation==held);
 wire append=used=={1'b0,probe};
 wire match=key_q[12:0]==word_in[12:0];
 wire resolve=valid&&state==COMPARE&&(append||match);
 wire [1:0] mask=active?2'b01:2'b10;
 wire [1:0] banks=append?2'b00:key_q[14:13];
 wire need=!(|(banks&mask));
 wire [5:0] col=x+cell_addr;
 wire [10:0] dest={col[5],group_no,col[4:0]};
 assign row_ready=valid&&state==ROW;
 assign prepared=valid&&(state==WAIT_SEAL||state==WAIT_ACK);
 assign approved=valid&&state==WAIT_ACK;
 assign issue=valid&&state==OUTPUT_KEY&&key_q[15];
 assign slot=probe;
 assign tag=key_q[12:0];
 always @(posedge clk)begin
  key_q<=keys[probe];
  map_data<=page[address];
  if(alive&&state==INIT&&seed_key&&used<1024)keys[used[9:0]]<={1'b0,seed_data[14:0]};
  else if(resolve&&need)keys[probe]<={1'b1,banks|mask,word_in[12:0]};
  else if(issue)keys[probe]<={1'b0,key_q[14:0]};
  if(alive&&state==INIT&&seed_map&&loaded<2048)page[loaded[10:0]]<=seed_data;
  else if(resolve)page[dest]<={4'b0010,word_in[14:13],probe};
 end
 always @(posedge clk)begin
  if(reset||stop)begin
   state<=INIT;fault<=!reset;loaded<=0;used<=1;probe<=1;cell_addr<=0;
   last_gen<=previous;active<=seed_active;
  end else if(!fault)begin
   if((running&&generation!=held)||(ack&&!approved)||(seal&&state!=WAIT_SEAL)||
      (start&&running)||(row_valid&&!row_ready)||((seed_map||seed_key)&&state!=INIT))fault<=1;
   case(state)
    INIT,IDLE:begin
     if(seed_key)begin
      if(used>=1024||seed_map||seed_data[15])fault<=1;
      else used<=used+1'b1;
     end
     if(seed_map)begin
      if(loaded>=2048)fault<=1;
      else loaded<=loaded+1'b1;
     end
     if(start)begin
      if(loaded!=2048||seed_key||seed_map||previous!=last_gen||
         last_gen==65535||generation!=last_gen+1'b1)fault<=1;
      held<=generation;group_no<=0;state<=ROW;
     end
    end
    ROW:if(row_valid)begin
     if(group_id!=group_no)fault<=1;
     x<=column;cell_addr<=0;state<=FETCH;
    end
    FETCH:state<=CELL_IN;
    CELL_IN:begin
     if(cell_data[15])fault<=1;
     word_in<=cell_data;probe<=1;state<=READ_KEY;
    end
    READ_KEY:state<=COMPARE;
    COMPARE:if(resolve)begin
     if(append)used<=used+1'b1;
     if(cell_addr==32)begin
      if(group_no==28)begin probe<=1;state<=LIST;end
      else begin group_no<=group_no+1'b1;state<=ROW;end
     end else begin cell_addr<=cell_addr+1'b1;state<=FETCH;end
    end else if(probe==1023)fault<=1;
    else begin probe<=probe+1'b1;state<=READ_KEY;end
    LIST:state<=OUTPUT_KEY;
    OUTPUT_KEY:if({1'b0,probe}+11'd1==used)state<=WAIT_SEAL;
    else begin probe<=probe+1'b1;state<=LIST;end
    WAIT_SEAL:if(seal)state<=WAIT_ACK;
    WAIT_ACK:if(ack)begin
     if(ack_gen!=held)fault<=1;
     else begin last_gen<=held;active<=!active;state<=IDLE;end
    end
    default:fault<=1;
   endcase
  end
 end
endmodule
