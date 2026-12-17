// SPDX-License-Identifier: MIT
// Cut a deferred prefix at every record. Also withdraw the warm lease
// before counts, with responses stalled at both ends of the interface.
module rows1227_tb #(parameter integer PREFIX=160);
 bit clk,reset,warm,cancel,early,owned;
 bit [7:0] rows;
 wire query,valid,busy,freed,ready;
 wire [2:0] kind;
 wire [12:0] idx;
 wire [95:0] tx;
 wire [3:0] error;
 reg response,hit;
 reg [63:0] data;
 integer tick=0,seen,maps,decl,abort_count,ordinary,cut;
 always #5 clk=~clk;
 assign ready=tick%5!=0 && tick%5!=1;
 nes_native_export203 dut(.clk(clk),.reset(reset),.warm_map(warm),.cancel(cancel),
  .enable(1'b1),.early_capture(early),.start_permitted(1'b1),.discard_permitted(1'b1),
  .frame_owned(owned),.geometry_valid(1'b1),.frame_generation(16'd7),
  .patch_count(3'd0),.row_count(rows),.object_count(8'd0),.exception_count(8'd0),
  .group_count(6'd2),.palette_count(6'd1),.query(query),.query_kind(kind),
  .query_index(idx),.response(response),.hit(hit),.data(data),.release_frame(freed),
  .tx_valid(valid),.tx_ready(ready),.tx_data(tx),.ack_valid(1'b0),.ack_accept(1'b0),
  .ack_generation(16'd7),.busy(busy),.error(error));
 always @(posedge clk)begin
   tick<=tick+1;
   if(tick>60000)$fatal(1,"timeout");
   response<=query;
   hit<=query && (owned || tick%7!=1);
   data<=kind==1 ? idx%16 : 0;
   if(query && kind==1 && idx>=rows)$fatal(1,"read beyond row");
   if(reset)begin seen=0;maps=0;decl=0;abort_count=0;ordinary=0;end
   else if(valid && ready)begin
     if(tx[92:77]!=7)$fatal(1,"gen");
     case(tx[95:93])
       0:maps++;
       7:case(tx[76:64])
         2:abort_count++;
         5:begin
           if(!owned || tx[63:48]!=(warm?16'h2238:16'h2234))$fatal(1,"counts");
           if(maps!=(warm?0:17))$fatal(1,"fallback %d",maps);
           decl++;
         end
         13'h1907:begin
           if(!decl)$fatal(1,"late rows");
           ordinary++;
         end
         default:if(tx[76:72]==1)begin
           seen++;
           if(decl || tx[71:64]!=seen*8 || tx[7:0]!=(seen*8-1)%16)$fatal(1,"prefix");
         end
       endcase
     endcase
   end
 end
 task start;
   reset=1;early=0;cancel=0;owned=0;rows=0;warm=1;
   repeat(3)@(negedge clk);
   reset=0;early=1;
   @(negedge clk);early=0;
 endtask
 initial begin
   for(cut=0;cut<=PREFIX/8;cut++)begin
     start();
     rows=PREFIX;
     while(seen<cut)@(negedge clk);
     cancel=1;@(negedge clk);cancel=0;
     while(busy)@(negedge clk);
     if(abort_count!=1 || decl || !error)$fatal(1,"abort");
   end
   for(cut=0;cut<=1;cut++)begin
     start();
     repeat(PREFIX)begin rows++;repeat(4)@(negedge clk);end
     while(seen<PREFIX/8)@(negedge clk);
     warm=cut;owned=1;rows=224;
     while(ordinary<(224-PREFIX)/8)@(negedge clk);
     if(decl!=1 || seen!=PREFIX/8 || error || abort_count)$fatal(1,"late");
   end
   $display("PASS1227 stop=%0d direct=1 fallback=1",PREFIX/8+1);
   $finish;
 end
endmodule
