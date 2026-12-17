// SPDX-License-Identifier: MIT
// Replay the OBJ stream for fixed OAM. Blank row commits isolate OBJ capacity.
module galaga1303;
 bit query;
 logic [10:0] slot;
 logic [63:0] reference;
 wire [63:0] response;
 wire hit;
 bit clk,reset,start,done,send,commit;
 logic [63:0] event_data;
 logic [7:0] y;
 wire [7:0] count,errors;
 wire valid,owned;
 nes_native_compact181 dut(.clk(clk),.reset(reset),.release_scene(1'b0),
  .begin_scene(start),.end_scene(done),.source_fault(1'b0),
  .next_rank({event_data[52:50],event_data[45:43]}),.event_valid(send),.event_data(event_data),
  .blank_no_fetch(1'b1),.row_commit(commit),.committed_row(y),.row_patched(1'b0),
  .query(query),.query_kind(2'd2),.query_address(slot),.data(response),.hit(hit),
  .object_count(count),.errors(errors),.owned(owned),.valid(valid));
 task tick;#5;clk=1;#5;clk=0;endtask
 integer f,total,expected;
 initial begin
  f=$fopen("pins.txt","r");if(!f)$fatal;
  for(int frame=1;frame<=3600;frame++)begin
   if($fscanf(f,"%d %d",total,expected)!=2)$fatal;
   reset=1;tick();reset=0;start=1;tick();start=0;
   for(int i=0;i<total;i++)begin
    if($fscanf(f,"%h",event_data)!=1)$fatal;
    repeat(2) tick();send=1;tick();send=0;
   end
   commit=1;
   for(y=0;y<224;y++)tick();
   commit=0;done=1;tick();done=0;tick();
   if(owned!==1 || valid!==(expected<=128) || count!==(expected>128?128:expected)
      || errors!==(expected>128?8'h20:8'h00))$fatal(1,"frame=%d expected=%d count=%d errors=%h",frame,expected,count,errors);
   if(!valid)$fatal(1,"unexpected rejection");
   query=1;
   for(slot=0;slot<count;slot++)begin
    if($fscanf(f,"%h",reference)!=1)$fatal;
    tick();
    if(hit!==1 || response!==reference)$fatal(1,"frame=%d slot=%d got=%h expected=%h",frame,slot,response,reference);
   end
   query=0;
  end
  $display("PASS fixed OAM replay frames=3600 overflow=0 checked records");
  $finish;
 end
endmodule
