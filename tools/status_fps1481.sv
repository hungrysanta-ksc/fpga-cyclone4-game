// SPDX-License-Identifier: MIT
// Physical SPI edges, milestone writes and the unmodified responder.
module status_fps1481;
 bit clk,reset,active,ss,sck,mosi,wr,rd,head,retire,pawr;
 bit [23:0] addr;
 bit [7:0] data;
 wire selected,miso;
 always #5 clk=~clk;
 nes_screen_status151 dut(
   .clk(clk),.reset(reset),.active(active),.pawr_n(pawr),.port_id(8'h18),
   .tr_head(head),.tr_retired(retire),.trace_cancel(1'b0),
   .address(addr),.read_n(rd),.write_n(wr),.romsel_n(1'b1),.data_in(data),
   .bus_drive(1'b0),
`ifdef MN4
   .drive_reset(1'b0),
`endif
   .SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.selected(selected),.miso(miso));
 task automatic delay(input integer n);
   repeat(n) @(negedge clk);
 endtask
 task automatic write(input bit [23:0] a,input bit [7:0] d);
   addr=a;data=d;delay(5);wr=0;delay(7);wr=1;delay(6);
 endtask
 logic [55:0] response;
 task automatic get(input bit [7:0] cmd,input integer halfperiod);
   ss=0;delay(5);
   for(integer i=63;i>=0;i--)begin
     mosi=i>=56?cmd[i-56]:0;delay(halfperiod);
     if(i<56)begin
       if(selected!==1'b1)$fatal(1,"no select");
       response[i]=miso;
     end
     sck=1;delay(halfperiod);sck=0;
   end
   ss=1;delay(8);
   if(selected!==1'b0)$fatal(1,"release");
 endtask
 task automatic status(input bit [7:0] stage,input bit [7:0] error,input integer divider);
   logic [55:0] expected;
   get(8'h73,divider);
   expected={8'he6,stage,error,active,7'd0,16'd0,8'd3};
   expected[31:24]=active?8'h40:8'h00;
`ifdef BROKEN
   expected={expected[52:32],3'b0,expected[31:0]};
   // The duplicate zeros follow the drive and active bits.
   expected[34:24]=active?11'h200:11'h000;
`endif
   $display("STATUS stage=%02h rx=%014h",stage,response);
   if(response!==expected)$fatal(1,"expected %014h",expected);
 endtask
 initial begin
   reset=1;ss=1;wr=1;rd=1;pawr=1;delay(9);reset=0;delay(12);
   status(0,0,8);
   active=1;delay(10);status(0,0,8);
   write(24'h007000,8'h41);status(8'h41,0,8);
   write(24'h007000,8'h03);status(8'h03,0,16);
   get(8'h7a,8);
   if(response!==56'h00ff0000000000)$fatal(1,"menu %h",response);
   head=1;delay(1);head=0;delay(6);
   addr=24'h006001;delay(6);rd=0;delay(7);rd=1;delay(8);
   addr=24'h7f0123;rd=0;delay(8);pawr=0;delay(8);pawr=1;delay(7);rd=1;delay(8);
   retire=1;delay(1);retire=0;delay(2);
   get(8'h78,8);
   $display("TRACE %014h",response);
   if(response[55:24]!==32'h018001d0)$fatal(1,"trace");
   write(24'h007001,8'h29);status(8'h03,8'h29,8);
   reset=1;active=0;delay(6);reset=0;delay(10);status(0,0,8);
   $display("PASS STATUS MENU DMA RESET");
   $finish;
 end
endmodule
