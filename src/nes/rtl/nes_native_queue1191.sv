// SPDX-License-Identifier: MIT
// Store pending input in the unused suffixes of the two external row pages.
// The row checker retains a physically separate copy. One registered request
// owns the scratch port until completion, even across backpressure.
module nes_native_queue1191(
 input wire src_clk,dst_clk,reset,src_valid,output wire src_ready,input wire [95:0] src_data,
 output reg dst_valid,input wire dst_ready,output reg [95:0] dst_data,
 output reg qmem_req,qmem_we,output wire [12:0] qmem_addr,
 output wire [7:0] qmem_wdata,input wire [7:0] qmem_rdata,input wire qmem_done,
 output reg qmem_fault);
 wire in_valid,in_ready;
 wire [95:0] incoming;
 nes_native_mailbox165 #(.WIDTH(96)) cdc(.src_clk(src_clk),.dst_clk(dst_clk),.reset(reset),
   .src_valid(src_valid),.src_ready(src_ready),.src_data(src_data),
   .dst_valid(in_valid),.dst_ready(in_ready),.dst_data(incoming));
 wire host_reset;
 nes_domain_reset124 release_host(.clk(dst_clk),.raw_reset(reset),.reset(host_reset));
 function automatic [12:0] advance(input [12:0] ptr);
   advance=(&ptr[11:0]) ? {~ptr[12],12'h880} : ptr+13'd1;
 endfunction
 reg [12:0] writer,reader,check_at;
 wire [12:0] next_writer=advance(writer);
 assign qmem_addr=qmem_we?writer:reader;
 reg [3:0] position,read_left;
 wire map=incoming[95:93]==0;
 wire write_last=map ? position==2 : position==11;
 wire write_end=incoming[95:93]==7 && incoming[76:64]==1;
 assign qmem_wdata=map ? (position==0 ? {7'd0,incoming[63]} :
                         position==1 ? incoming[15:8] : incoming[7:0]) :
                         incoming[95-position*8 -: 8];
 assign in_ready=qmem_done && qmem_req && qmem_we && write_last && !qmem_fault;
 wire can_write=in_valid && next_writer!=reader;
 wire can_read=writer!=reader && (!dst_valid || dst_ready);
 reg prefer_read,reading_map,last_cell,check_pending;
 reg [87:0] partial;
 reg [15:0] generation,write_crc,read_crc,expected_crc;
 reg [12:0] cell_index;
 wire [95:0] decoded={partial,qmem_rdata};
 wire [15:0] checksum=qmem_we ? write_crc:read_crc;
 function automatic [15:0] fold(input [15:0] prev,input [7:0] value);
   integer i;reg [15:0] tmp;begin
     tmp=prev^{value,8'd0};
     for(i=0;i<8;i=i+1)tmp=(tmp<<1)^(tmp[15]?16'h1021:16'd0);
     fold=tmp;
   end
 endfunction
 wire [15:0] next_crc=fold(checksum,qmem_we?qmem_wdata:qmem_rdata);
 wire at_end=check_pending && reader==check_at;
 wire decoded_end=read_left==1 && !reading_map && decoded[95:93]==7 && decoded[76:64]==1;
 always @(posedge dst_clk or posedge host_reset)begin
   if(host_reset)begin
     reader<=13'h880;writer<=13'h880;qmem_req<=0;qmem_we<=0;qmem_fault<=0;
     dst_valid<=0;position<=0;read_left<=0;prefer_read<=0;check_pending<=0;
     generation<=0;cell_index<=0;write_crc<=16'hffff;read_crc<=16'hffff;
   end else begin
     if(dst_ready)dst_valid<=0;
     if(!qmem_req && !qmem_fault && (can_write || can_read))begin
       qmem_we<=can_write && !(prefer_read && can_read);
       qmem_req<=1;
     end
     if(qmem_req && qmem_done)begin
       qmem_req<=0;prefer_read<=qmem_we;
       if(qmem_we)begin
         writer<=next_writer;
         position<=write_last ? 4'd0 : position+1'b1;
         write_crc<=next_crc;
         if(write_last && write_end)begin
           check_pending<=1;check_at<=writer;expected_crc<=next_crc;write_crc<=16'hffff;
         end
       end else begin
         reader<=advance(reader);partial<={partial[79:0],qmem_rdata};read_crc<=next_crc;
         if((at_end!=decoded_end) || (at_end && next_crc!=expected_crc))begin
           qmem_fault<=1;dst_valid<=0;
         end else if(read_left==0)begin
           reading_map<=qmem_rdata[7:5]==0;last_cell<=qmem_rdata[0];
           read_left<=qmem_rdata[7:5]==0 ? 4'd2 : 4'd11;
         end else begin
           read_left<=read_left-1'b1;
           if(read_left==1)begin
             if(reading_map)begin
               dst_data<={3'd0,generation,cell_index,last_cell,47'd0,partial[7:0],qmem_rdata};
               cell_index<=cell_index+1'b1;
             end else begin
               dst_data<=decoded;
               if(decoded[95:93]==7 && decoded[76:64]==0)begin
                 generation<=decoded[92:77];cell_index<=0;
               end
             end
             dst_valid<=1;
             if(at_end)begin check_pending<=0;read_crc<=16'hffff;end
           end
         end
       end
     end
   end
 end
endmodule
