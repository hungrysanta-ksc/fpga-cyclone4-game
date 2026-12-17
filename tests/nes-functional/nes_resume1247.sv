// SPDX-License-Identifier: MIT
// Clocked with the journal. The reader compares the actual cold packets
// against the SRAM result before forwarding their final receipt.
// Neither completion of a speculative write nor a queue credit is a fence.
module nes_resume1247(
 input wire clk,reset,stop,failed,cold,running,writing,at_end,publish,target,
 input wire [19:0] record,expected,input wire [15:0] gen,
 input wire cold_commit,input wire [15:0] cold_owner,input wire proof_valid,hdone,
 input wire [7:0] proof_byte,hrdata,input wire [11:0] proof_offset,
 output wire proof_req,proof_take,output wire [12:0] proof_addr,
 output wire seed,seal,accept,permit,output reg bad
);
 reg [1:0] committed;
 reg [12:0] count;
 wire live=!stop&&!reset&&!bad&&!failed;
 assign permit=live && committed==2;
 assign seed=live && !permit && running && cold;
 // The row walk emits all 32x128 bytes in descending order within a row.
 wire match=record==expected && record[19:8]==(count[11:0]^12'h07f);
 // While published, the history writer has released the SRAM port.
 // The checked E1 stream holds each byte and offset through proof_take.
 // Linear map order is page/row/column. History is row/page/column.
 reg [12:0] seen;
 reg mismatch;
 assign proof_req=seed && publish && proof_valid && !seen[12];
 assign proof_addr={target,seen[10:6],seen[11],seen[5:0]};
 assign proof_take=proof_req && hdone;
 wire checked_bank=seen[12] && !mismatch && !proof_valid;
 always @(posedge clk)
  if(reset||stop||!seed||accept)begin seen<=0;mismatch<=0;end
  else if(proof_take)begin
   seen<=seen+1'b1;
   if(proof_offset!=seen[11:0] || proof_byte!=hrdata)mismatch<=1;
  end else if(proof_valid && seen[12])mismatch<=1;
 assign seal=seed && at_end && count==4096;
 assign accept=seed && publish && count==4096 && cold_commit &&
               cold_owner==gen && gen==committed+16'd1 &&
               target!=committed[0] && checked_bank;
 always @(posedge clk)
  if(reset||stop)begin committed<=0;count<=0;bad<=0;end
  else if(failed || (cold_commit && !accept) ||
          (seed && writing && (!match || count==4096)) ||
          (seed && at_end && count!=4096)) bad<=1;
  else if(accept)begin committed<=committed+1'b1;count<=0;end
  else if(seed && writing)count<=count+1'b1;
endmodule
