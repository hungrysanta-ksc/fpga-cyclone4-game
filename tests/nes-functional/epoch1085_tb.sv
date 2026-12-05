module epoch1085_tb;
 reg mem=0, nes=0, reset=1, cold=1, start=0;
 reg [19:0] size=20'h80000;
 wire ready,writing;
 wire [31:0] epoch;
 nes_source_epoch207 dut(mem,nes,reset,cold,start,1'b0,1'b1,1'b1,1'b0,size,ready,,writing,epoch);
 task step; #2;mem=1;#2;mem=0;#1;endtask
 task settle;repeat(8)begin #2;nes=1;#2;nes=0;end #1;endtask
 initial begin
   step();settle();reset=0;cold=0;start=1;step();start=0;
   settle();if(ready!==0 || !writing)$fatal(1,"early epoch");
   step();settle();if(!ready || epoch!==1)$fatal;
   cold=1;#1;if(ready!==0)$fatal;
   cold=0;settle();if(!ready || epoch!==1)$fatal;
   size=20'h40000;#1;if(ready!==0)$fatal;
   size=20'h80000;
   dut.serial=32'hfffffffd;
   start=1;step();step();start=0;step();settle();
   if(!ready || epoch!==32'h80000000 || dut.serial!==32'hffffffff)$fatal;
   start=1;step();step();start=0;step();settle();
   if(ready!==0 || !dut.exhausted || dut.serial!==32'hffffffff)$fatal;
   reset=1;step();settle();reset=0;start=1;step();start=0;step();settle();
   if(!ready || epoch!==1)$fatal;
   $display("PASS epoch admission, STOP, final ID, saturation and reset");$finish;
 end
endmodule
