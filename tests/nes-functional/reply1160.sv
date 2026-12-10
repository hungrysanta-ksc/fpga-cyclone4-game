module reply1160;
 bit mem_clk,reset=1,SPI_SS=1,SPI_SCK,SPI_MOSI;
 always #3 mem_clk=!mem_clk;
 bit load_ready=1,loaded,run_enable,boot_fault,check_ready,check_response,check_fault;
 bit [3:0] boot_error;
 bit [20:0] loaded_bytes,check_response_address;
 bit [7:0] check_data;
 wire spi_miso,spi_selected,load_begin,load_chr32,load_valid,load_end,start,stop,fault,check_enable,check_request;
 wire [7:0] load_data;
 wire [3:0] error_code;
 wire [20:0] check_address;
 nes_rom_spi_check current(.*);
 original old(.spi_miso(),.spi_selected(),.load_begin(),.load_chr32(),.load_valid(),.load_end(),
   .start(),.stop(),.fault(),.check_enable(),.check_request(),.load_data(),.error_code(),.check_address(),.*);
 always @(negedge mem_clk) if(!reset)begin
   if(current.snapshot!==old.snapshot || spi_miso!==old.spi_miso ||
      current.spi_selected!==old.spi_selected || current.error_code!==old.error_code ||
      current.load_begin!==old.load_begin || current.stop!==old.stop)
     $fatal(1,"reply mismatch byte %d bit %d",current.byte_count,current.bit_count);
   loaded_bytes<=loaded_bytes+1'b1;
 end
 task automatic send(input int cmd,bits);
   SPI_SS=0;repeat(5)@(negedge mem_clk);
   for(int i=0;i<bits;i++)begin
     SPI_MOSI=i<8 ? cmd[7-i] : i[0];
     repeat(5)@(negedge mem_clk); SPI_SCK=1;
     repeat(5)@(negedge mem_clk); SPI_SCK=0;
   end
   repeat(5)@(negedge mem_clk);SPI_SS=1;
   repeat(340)@(negedge mem_clk);
 endtask
 initial begin
   repeat(4)@(negedge mem_clk);reset=0;
   for(int k=0;k<256;k++)begin boot_error=k;send(k,64);end
   for(int k=0;k<=80;k++)begin send('h6a,k);send('h60,k);end
   $display("PASS cycle exact snapshot and MISO, all 256 commands and 162 length cases");$finish;
 end
endmodule
