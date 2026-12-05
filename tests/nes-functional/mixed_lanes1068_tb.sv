// Advance real plans through FETCH, WAIT and EMIT. Compute the expected
// request address from the original fixed descriptor layout independently.
module mixed_lanes1068_tb;
 reg clk=0,reset=1,valid=0,response=0;
 reg [15:0] gen=1;
 reg [1:0] kind;
 reg [13:0] tag;
 reg [47:0] rows;
 reg [111:0] alternates;
 reg [7:0] alt_mask,mask;
 wire ready,req,done,fault,emit;
 wire [17:0] address;
 reg [17:0] ack_address;
 wire [4:0] idx;
 wire [7:0] data;
 integer plans=0,requests=0;
 nes_tile205 #(.EXTERNAL_PLAN(1)) dut(.clk(clk),.reset(reset),.stop(1'b0),
   .plan_valid(valid),.plan_ready(ready),.plan_short(1'b0),.plan_kind(kind),
   .plan_generation(gen),.lease_generation(gen),.lease_valid(1'b1),.plan_slot(10'd1),
   .plan_rows(rows),.plan_tag(tag),.plan_mask(mask),.plan_alt_mask(alt_mask),.plan_alt_tags(alternates),
   .mem_ready(1'b1),.mem_idle(!response),.mem_request(req),.mem_address(address),
   .mem_response(response),.mem_error(1'b0),.response_address(ack_address),
   .response_generation(gen),.response_data(8'ha5),.from_rom(1'b0),.second_plane(8'd0),
   .out_ready(1'b1),.out_data(data),.out_index(idx),.out_valid(emit),.done(done),.fault(fault));
 always #5 clk=~clk;
 always @(posedge clk) begin
   response<=req;
   if(req)begin
     if(address!=={((idx[0] || !alt_mask[idx/2]) ? tag : 14'(alternates>>(14*(idx/2)))),idx[0],3'(rows>>(3*idx))})$fatal(1,"address %d",idx);
     requests++;ack_address<=address;
   end
 end
 initial begin
   repeat(2)@(negedge clk);reset=0;
   for(integer n=0;n<128;n++)begin
     kind=n%2;tag=$random;alt_mask=kind?0:$random;mask=kind?(8'h1|8'(n)):8'hff;
     rows={$random,$random};alternates={$random,$random,$random,$random};
     valid=1;@(negedge clk);valid=0;
     for(integer i=0;i<(kind?32:16);i++)begin
       while(!emit)begin if(fault)$fatal;@(negedge clk);end
       if(idx!==i[4:0] || data!==((kind && (i>=16 || !mask[i/2])) ? 8'd0 : 8'ha5))$fatal(1,"emit");
       @(negedge clk);
     end
     if(!done)$fatal;gen++;plans++;
   end
   $display("PASS lane requests=%0d plans=%0d",requests,plans);$finish;
 end
 initial begin repeat(30000)@(posedge clk);$fatal(1,"timeout");end
endmodule
