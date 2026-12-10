`timescale 1ns/1ps
module fire1082_planes;
reg clk=0, reset=1, stop=0, plan=0, corrupt=0;
always #5 clk=!clk;
logic [13:0] tag;
wire ready,rreq,mreq,done,fault,valid;
wire [17:0] raddr;
wire [21:0] maddr;
wire [7:0] data;
wire [4:0] idx;
reg rreply=0,mreply=0;
reg [17:0] rkey;
reg [21:0] mkey;
reg [7:0] rdata,mdata;
reg [47:0] rows;
integer low_page,high_page,issued=0,emitted=0,plans=0;
function automatic [7:0] fixture(input integer p);
  return 8'(p ^ (p>>5) ^ (p>>12));
endfunction
function automatic integer expected_address(input integer i);
  return (i[0]?high_page:low_page)*4096 + 'hfd0 + 8*i[0] + i/2;
endfunction
nes_source_tile192 #(.EXTERNAL_PLAN(1)) dut(.clk(clk),.reset(reset),.stop(stop),
 .frame_owned(1'b1),.geometry_valid(1'b1),.source_ready(1'b1),
 .source_writing(1'b0),.live_epoch(32'd1),.captured_epoch(32'd1),.frame_generation(16'd19),
 .plan_valid(plan),.plan_ready(ready),.plan_kind(2'd0),.plan_generation(16'd19),
 .plan_slot(10'd1),.plan_tag(tag),.plan_rows(rows),.plan_mask(8'hff),.plan_alt_mask(8'd0),.plan_alt_tags(112'd0),
 .qualified_slot(1'b1),.core_safe(1'b1),.core_request(1'b0),.core_address(22'd0),
 .mem_ready(1'b1),.mem_request(mreq),.mem_address(maddr),.mem_response(mreply),.mem_error(1'b0),
 .mem_response_address(mkey),.mem_data(mdata),.chr_ready(1'b1),.chr_idle(1'b1),.chr_req(rreq),.chr_addr(raddr),
 .chr_reply(rreply),.chr_reply_addr(rkey),.chr_reply_gen(16'd19),.chr_error(1'b0),.chr_q(rdata),
 .out_ready(1'b1),.out_valid(valid),.out_data(data),.out_index(idx),.done(done),.fault(fault));
always @(posedge clk)begin
  mreply<=mreq;rreply<=rreq;
  if(mreq||rreq)begin
    if((rreq && mreq) || rreq !== (expected_address(issued)/4096==32))$fatal(1,"responder");
    if(rreq && raddr!==18'(expected_address(issued)))$fatal(1,"RAM key");
    if(mreq && maddr!==22'('h200000+expected_address(issued)))$fatal(1,"ROM key");
    rkey<=raddr^corrupt;mkey<=maddr^corrupt;
    rdata<=fixture(raddr);mdata<=fixture(maddr[17:0]);
    issued++;
  end
  if(valid)begin
    if(corrupt || idx!=emitted || data!==fixture(expected_address(emitted)))$fatal(1,"wrong output");
    emitted++;
  end
end
task automatic submit(input int lo, hi, input bit damage);
  @(negedge clk);low_page=lo;high_page=hi;issued=0;emitted=0;corrupt=damage;
  tag=lo==hi ? (lo<<8)|'hfd : 'h3000|(lo<<6)|hi;
  if(!ready)$fatal(1,"admission");plan=1;@(negedge clk);plan=0;
  wait(done||fault);
  if(fault!==damage || (!damage && (issued!=16 || emitted!=16)))$fatal(1,"incomplete/wrong tile");
  plans++;
endtask
initial begin
  for(int i=0;i<16;i++)rows[3*i+:3]=i/2;
  repeat(4)@(negedge clk);reset=0;
  for (int a=0;a<=32;a++) for (int b=0;b<=32;b++) submit(a,b,0);
  submit(32,0,1);@(negedge clk);stop=1;@(negedge clk);reset=1;stop=0;
  repeat(3)@(negedge clk);reset=0;submit(0,32,1);
  $display("PASS 1089 plane-page pairs plus bad RAM/ROM response keys");$finish;
end
initial begin #1200000;$fatal(1,"timeout %d plans",plans);end
endmodule
