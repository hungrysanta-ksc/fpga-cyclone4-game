// SPDX-License-Identifier: MIT
// One SNES_SYSCLK domain. CPU address/data are stable over the bus strobe.
// The producer never revisits a live record. A status read freezes only the
// published prefix. A successful receipt is distinct from the display ACK.
module nes_window1207 #(parameter bit ROW_BUFFER=0)(
 input wire clk,reset,stop,start,seal,valid_geometry,finished,failed,
 input wire [15:0] generation,input wire [5:0] groups,
 input wire map_put,input wire [10:0] word_at,input wire [15:0] value,
 input wire [23:0] address,input wire read_n,write_n,input wire [7:0] din,
 output reg [7:0] dout,output wire selected,output wire source_free,
 output wire busy,output wire fault,output wire cold,output wire active,
 output wire retired,output wire writing,output wire drained
);
 reg running,invalid,locked,final_batch,staged;
 reg [15:0] gen,prior[0:1],echo;
 reg [3:0] echoed;
 reg echo_bank;
 reg [11:0] clear_at;
 reg [5:0] rows_ready,x;
 reg [12:0] head,tail;
 reg [7:0] length,idx;
 reg [2:0] lane;
 reg receipt;
 reg read_q,write_q;
 wire rd=!read_n && write_n && !read_q;
 wire wr=read_n && !write_n && !write_q;
 wire ctl=address[23:5]==19'h303;
 wire status=ctl && address[4:0]==9;
 wire consume=ctl && address[4:0]==10;
 wire display=ctl && address[4:0]==2;
 wire window=address[23:10]==14'h1040;
 wire descriptor=address[23:4]==20'h41040;
 assign selected=window || descriptor || (ctl && (address[4:0]==0 || display ||
   address[4:0]==8 || status || consume || address[4:0]==11 || address[4:2]==4));
 wire [11:0] pos;
 wire [19:0] record,expected;
 wire request,offer,target,last,publish,release_check,checker_fault;
 wire [1:0] usable;
 wire [31:0] owner;
 wire clear_done=clear_at[11];
 wire reset_job=reset||stop||invalid;
 wire fresh=start && !running && clear_done && !reset_job;
 wire [12:0] pending=tail-head;
 wire room=pending<128;
 wire overflow=running && !cold && offer && tail>=128;
 wire alive=!reset_job && !failed && !checker_fault;
 wire at_end=drained && staged && finished;
 wire grant=pos[11:7]<rows_ready || (staged && finished);
 wire available=running && alive && !locked && receipt==0 &&
                (pending!=0 || at_end);
 wire [6:0] entry=head[6:0]+address[7:1];
 (* ramstyle="M9K" *) reg [39:0] records[0:127];
 reg [39:0] pair;
 reg [9:0] offset;
 reg [7:0] control;
 wire [11:0] actual={record[14],record[19:15],record[13:8]};
 wire [11:0] independent={expected[14],expected[19:15],expected[13:8]};
 wire fence=receipt && echoed==15 && echo==gen && echo_bank==target;
 wire reverse_sample,bad_row;
 wire [7:0] current_byte,previous_byte;
 wire rejected=running && (bad_row || failed || checker_fault || overflow ||
               (seal && !staged && !valid_geometry) || (map_put && word_at[9:5]!=rows_ready[4:0]));
 wire ack=alive && !rejected && !start && wr && display && publish && fence && din==1;
 assign source_free=staged && running && alive;
 assign busy=running || !clear_done;
 assign fault=invalid||rejected;
 generate if(ROW_BUFFER)begin: compact
   nes_rows1208 rows(.bad(bad_row),.*);
 end else begin: full
  wire [11:0] pa={pos[6],pos[11:7],pos[5:0]};
  (* ramstyle="M9K" *) reg [15:0] page[0:2047];
  (* ramstyle="M9K" *) reg [7:0] history[0:8191];
  reg [15:0] pg;
  reg [7:0] old;
  reg high;
  wire [12:0] ha={target,pa};
  assign bad_row=0;
  assign current_byte=high?pg[15:8]:pg[7:0];
  assign previous_byte=old;
  always @(posedge clk)begin
   if(!clear_done || (running && map_put && alive && !rejected))
     page[clear_done?word_at:clear_at[10:0]]<=clear_done?value:16'd0;
   pg<=page[pa[11:1]];high<=pa[0];old<=history[ha];
   if(writing)history[ha]<=record[7:0];
  end
 end endgenerate
 always @(posedge clk)begin
   if(writing)begin
     records[tail[6:0]]<={independent,expected[7:0],actual,record[7:0]};
   end
   pair<=records[entry];offset<=address[9:0];
 end

 nes_split1204 #(.ROW_MODE(1),.MAP_ONLY(1)) check_map(
  .clk(clk),.reset(reset),.stop(stop||invalid),.start(fresh),.owned(fresh||running),
  .ticket({16'd0,fresh?generation:gen}),.side_ticket({16'd0,gen}),.ack_ticket({16'd0,echo}),
  .side_done(fence),.side_bank(target),.side_kind(3'd4),
  .ack(ack),.ack_bank(echo_bank),.grant(grant),.take(room && !rejected),
  .reverse_sample(reverse_sample),.page_q(current_byte),.history_q(previous_byte),.request(request),.write(writing),
  .valid(offer),.map_drained(drained),.publish(publish),.released(release_check),
  .address(pos),.record(record),.expected(expected),.target(target),.chunk_end(last),
  .active(active),.cold(cold),.fault(checker_fault),.retired(retired),.owner(owner),.usable(usable));

 wire [9:0] expected_lane=lane<4?{1'b0,lane[1],idx[6:0],lane[0]}:
                            {1'b1,lane!=4,idx[6:0],1'b0};
 wire [15:0] base=cold ? 16'd0:prior[target];
 always @*begin
   dout=control;
   if(window)case(offset[9:8])
    0:dout=offset[0]?{4'd0,pair[19:16]}:pair[15:8];
    1:dout=offset[0]?{4'd0,pair[39:36]}:pair[35:28];
    2:dout=pair[7:0];
    3:dout=pair[27:20];
   endcase
 end
 always @(posedge clk)begin
   if(read_n || !read_q)begin
     control<=0;
     if(status)control<={7'd0,available};
     else if(ctl && (address[4:0]==0 || address[4:0]==8))control<={7'd0,alive};
     else if(descriptor && locked)case(address[3:0])
      0:control<=gen[7:0];1:control<=gen[15:8];
      2:control<=base[7:0];3:control<=base[15:8];
      4:control<={7'd0,target};6:control<=head[7:0];7:control<={3'd0,head[12:8]};
      8:control<=length;10:control<={7'd0,!final_batch};
      default:control<=0;
     endcase
   end
   read_q<=!read_n;write_q<=!write_n;
   if(reset||stop)begin
     clear_at<=0;running<=0;invalid<=0;staged<=0;
     read_q<=0;write_q<=0;locked<=0;receipt<=0;echoed<=0;
     head<=0;tail<=0;rows_ready<=0;gen<=0;
   end else if(invalid)running<=0;
   else begin
     if(!clear_done)clear_at<=clear_at+1'b1;
     if(start && !fresh)invalid<=1;
     if(fresh)begin
       running<=1;gen<=generation;staged<=0;echoed<=0;
       head<=0;tail<=0;rows_ready<=0;x<=0;locked<=0;receipt<=0;
     end
     if(running)begin
       if(rejected)invalid<=1;
       if(seal && !staged)staged<=1;
       if(map_put)begin
         x<=x+1'b1;
         if(x==32)begin rows_ready<=rows_ready+1'b1;x<=0;end
       end
       if(finished && staged && (rows_ready!=groups || x!=0))invalid<=1;
       if(writing)tail<=tail+1'b1;
       if(rd && status && available)begin
         length<=pending[7:0];final_batch<=at_end;locked<=1;idx<=0;lane<=0;
       end
       if(rd && window)begin
         if(!locked || idx>=length || address[9:0]!=expected_lane)invalid<=1;
         else if(lane==6)begin idx<=idx+1'b1;lane<=0;end
         else lane<=lane+1'b1;
       end
       if(wr && consume)begin
         if(!locked || idx!=length || lane!=0 || din!=1)invalid<=1;
         else begin
           head<=head+length;locked<=0;
           if(final_batch)receipt<=1;
         end
       end
       if(wr && display && !ack)invalid<=1;
       if(wr && ctl && address[4:2]==4 && receipt)begin
         echoed[address[1:0]]<=1;
         case(address[1:0])
           0:echo[7:0]<=din;
           1:echo[15:8]<=din;
           2:begin echo_bank<=din[0];if(|din[7:1])invalid<=1;end
           3:if(|din)invalid<=1;
         endcase
       end
       if(wr && ctl && address[4:0]==11)invalid<=1;
       if(ack)begin running<=0;prior[target]<=gen;end
     end
   end
 end
endmodule
