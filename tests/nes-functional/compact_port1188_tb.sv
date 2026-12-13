// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module compact_port1188_tb;
 reg raw=0,host=0;always #23.467 raw=!raw;always #6 host=!host;
 reg reset=1,begin_scene=0,end_scene=0,release_scene=0,query=0,row_commit=0,event_valid=0;
 reg [10:0] qa=0,idx=0;reg [7:0] committed_row=0;reg [63:0] event_data=0;
 reg want=0,alive=1;wire ready,error,borrow,available,owned,valid,hit;
 wire [10:0] ba;wire [15:0] word,q;wire [63:0] data;wire [7:0] errors;
 nes_capture_port1188 c(.clk(host),.raw_clk(raw),.reset(reset),.want(want),.index(idx),
  .gen(16'd91),.ready(ready),.error(error),.word(word),.borrow(borrow),.borrowed_addr(ba),
  .available(available),.alive(alive),.raw_gen(16'd91),.ram_q(q));
 nes_native_compact181 dut(.clk(raw),.reset(reset),.begin_scene(begin_scene),.end_scene(end_scene),
  .release_scene(release_scene),.source_fault(1'b0),.row_commit(row_commit),.row_patched(1'b0),
  .committed_row(committed_row),.blank_no_fetch(1'b0),.event_valid(event_valid),.event_data(event_data),
  .next_rank(3'd0),.query(query),.query_kind(2'd0),.query_address(qa),.data(data),.hit(hit),
  .owned(owned),.valid(valid),.errors(errors),.cell_we(borrow),.cell_addr(ba),
  .raw_cell(q),.port_available(available));
 function automatic [15:0] cell_at(input integer addr);
    integer col,group_tag;
    col=addr%33;group_tag=43+addr/33;
    cell_at={col[1:0],1'b1,group_tag[6:0],col[5:0]};
 endfunction
 task step;@(negedge raw);endtask
 integer borrows=0;
 always @(posedge raw)if(borrow)begin
    borrows<=borrows+1;
    if(query || dut.active || !alive)$fatal(1,"collector arbitration");
 end
 initial begin
   repeat(5)step();reset=0;begin_scene=1;step();begin_scene=0;
   for(int y=0;y<224;y++)begin
     for(int x=0;x<33;x++)begin
       event_data=0;event_data[63]=1;event_data[12:0]=((43+y/8)<<6)+x;event_data[15:13]=y[2:0];
       event_data[32:25]=y;event_data[40:33]=x;event_data[42:41]=x[1:0];event_valid=1;step();
     end
     event_valid=0;row_commit=1;committed_row=y;step();row_commit=0;
     while(dut.copy_busy)step();
   end
   end_scene=1;step();end_scene=0;step();
   if(!owned || !valid || errors!=0 || dut.group_count!=28)$fatal(1,"collector frame %h %d",errors,dut.group_count);
   for(int i=0;i<924;i++)begin
     query=1;qa=923-i;idx=i;want=1;
     repeat(8)begin step();if(!hit || data[15:0]!==cell_at(qa))$fatal(1,"native query");end
     query=0;
     wait(ready);if(error || word!==cell_at(i))$fatal(1,"borrowed cell %d %h",i,word);
     @(negedge host);want=0;repeat(4)@(negedge host);step();
   end
   release_scene=1;step();release_scene=0;alive=0;want=1;
   wait(ready);if(!error || borrows!=924)$fatal(1,"expired source");
   $display("PASS1188 compact capture, native query priority, 924 borrowed cells, expired generation");$finish;
 end
 initial begin #3000000;$fatal(1,"timeout");end
endmodule
