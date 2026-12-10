// Independently check both directions of the byte permutation at every offset.
module readback1071_tb;
 reg [19:0] offset;
 reg [21:0] pin_key;
 wire [19:0] returned_offset;
 nes_rom_boot dut(.check_address(offset),.check_response_address(returned_offset));
 initial begin
   force dut.check_pins=pin_key;
   for (int i=0;i<393216;i++) begin
     offset=i;
     if (i<262144) pin_key=i;
     else pin_key='h200000+(i-262144)/16*16+(i%8)*2+(i%16)/8;
     #1;
     if (dut.reader.check_address!==pin_key || returned_offset!==offset || !dut.address_valid)
       $fatal(1,"readback offset %h requested %h returned %h",offset,dut.reader.check_address,returned_offset);
   end
   offset=393216;#1;if(dut.address_valid)$fatal(1,"read beyond payload");
   $display("PASS readback mapping 393216 offsets");$finish;
 end
endmodule
