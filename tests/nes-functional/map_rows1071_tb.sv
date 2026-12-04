// Same 33 map words may cover several fine-Y wraps. The range limit is still hard.
module map_rows1071_tb;
 reg clk=0,reset=1,release_scene=0,begin_scene=0,end_scene=0,event_valid=0,row_commit=0;
 reg [63:0] event_data=0;
 reg [7:0] committed_row=0;
 reg query=0;
 reg [1:0] query_kind=0;
 reg [10:0] query_address=0;
 wire valid,owned,hit,response;
 wire [7:0] errors;
 wire [5:0] group_count;
 wire [63:0] data;
 always #2 clk=!clk;
 nes_native_compact181 dut(.clk(clk),.reset(reset),.release_scene(release_scene),
  .begin_scene(begin_scene),.end_scene(end_scene),.source_fault(1'b0),.next_rank(3'd0),
  .event_valid(event_valid),.event_data(event_data),.blank_no_fetch(1'b0),
  .row_commit(row_commit),.row_patched(1'b0),.committed_row(committed_row),
  .query(query),.query_kind(query_kind),.query_address(query_address),.data(data),
  .response(response),.hit(hit),.valid(valid),.owned(owned),.group_count(group_count),.errors(errors));
 task get(input int k, at, expected);
   query=1;query_kind=k;query_address=at;@(negedge clk);
   if(!response || !hit || data!==64'(expected))$fatal(1,"kind %0d index %0d got %h expected %h",k,at,data,expected);
   query=0;@(negedge clk);
 endtask
 task frame(input bit overflow);
   int tag,attr;
   begin_scene=1;@(negedge clk);begin_scene=0;
   for(int y=0;y<224;y++)begin
     for(int x=0;x<33;x++)begin
       tag=x+(overflow?y:0);attr=(x==32 && y>=109)?1:0;
       event_data=(64'(attr)<<41)|(64'(x)<<33)|(64'(y)<<25)|(64'((y*3)%8)<<13)|64'(tag);
       event_valid=1;@(negedge clk);event_valid=0;@(negedge clk);
     end
     committed_row=y;row_commit=1;@(negedge clk);row_commit=0;repeat(40)@(negedge clk);
   end
   end_scene=1;@(negedge clk);end_scene=0;repeat(4)@(negedge clk);
   if(!owned)$fatal;
   if(overflow)begin
     if(valid || errors!=8'h08 || group_count!=32)$fatal(1,"overflow %h",errors);
   end else begin
     if(!valid || errors || group_count!=2)$fatal(1,"did not retain two distinct maps %h %d",errors,group_count);
     for(int y=0;y<224;y++)get(1,y,(y>=109?8:0)+(y*3)%8);
     for(int x=0;x<33;x++)begin get(0,x,x);get(0,33+x,x+(x==32?16384:0));end
   end
   release_scene=1;@(negedge clk);release_scene=0;repeat(3)@(negedge clk);
 endtask
 initial begin
   repeat(4)@(negedge clk);reset=0;
   frame(0);frame(1);frame(0);
   $display("PASS map rows exact 33 words, 224 fine offsets, capacity reject and recovery");$finish;
 end
endmodule
