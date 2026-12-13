// SPDX-License-Identifier: MIT
// Compare against the pre-sharing queue on every qualified interface cycle.
module queue_compare1193(
 input wire src_clk,dst_clk,reset,src_valid,src_ready,dst_valid,dst_ready,
 input wire [95:0] src_data,dst_data,
 input wire qmem_req,qmem_we,qmem_done,qmem_fault,
 input wire [12:0] qmem_addr,input wire [7:0] qmem_wdata,qmem_rdata);
 wire ref_ready,ref_valid,ref_req,ref_we,ref_fault;
 wire [95:0] ref_data;
 wire [12:0] ref_addr;
 wire [7:0] ref_wdata;
 nes_queue_before1193 reference(.src_clk(src_clk),.dst_clk(dst_clk),.reset(reset),
   .src_valid(src_valid),.src_ready(ref_ready),.src_data(src_data),.dst_valid(ref_valid),
   .dst_ready(dst_ready),.dst_data(ref_data),.qmem_req(ref_req),.qmem_we(ref_we),
   .qmem_addr(ref_addr),.qmem_wdata(ref_wdata),.qmem_rdata(qmem_rdata),
   .qmem_done(qmem_done),.qmem_fault(ref_fault));
 always @(posedge src_clk) if(!reset && src_ready!==ref_ready)
   $fatal(1,"source handshake moved");
 always @(posedge dst_clk) if(!reset)begin
   if({dst_valid,qmem_fault,qmem_req}!=={ref_valid,ref_fault,ref_req})
     $fatal(1,"valid, fault or SRAM request moved");
   if(dst_valid && dst_data!==ref_data)
     $fatal(1,"held data differs, ready=%d",dst_ready);
   if(qmem_req && ({qmem_we,qmem_addr}!=={ref_we,ref_addr} ||
                  (qmem_we && qmem_wdata!==ref_wdata)))
     $fatal(1,"different SRAM transaction");
 end
endmodule

bind input_queue1191_tb queue_compare1193 compare(.*);
