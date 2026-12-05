module vrc6blocks1078;
 bit clk,reset,valid;bit [95:0] record;wire ready;
 always #5 clk=!clk;
 nes_native_spi165 dut(.clk(clk),.reset(reset),.SPI_SS(1'b1),.SPI_SCK(1'b0),.SPI_MOSI(1'b0),
   .phase(1'b0),.source_release(1'b0),.source_start(1'b0),.record_valid(valid),.record_ready(ready),
   .record_data(record),.ack_ready(1'b1));
 task send(input bit [95:0] value);
   @(negedge clk);while(!ready)@(negedge clk);
   valid=1;record=value;@(negedge clk);valid=0;
 endtask
 function automatic [15:0] update_crc(input [15:0] acc,input [7:0] data);
   reg [15:0] sum;begin sum=acc^{data,8'b0};
     repeat(8)sum=sum[15] ? (sum<<1)^16'h1021 : sum<<1;
     return sum;
   end
 endfunction
 localparam GEN=16'h1234,BASE=13'd0;
 int runs,file_id;
 initial begin
   for(int header=0;header<2;header++)for(int n=1;n<=(header?80:84);n++)begin
     automatic int prefix=header*12;
     reg [15:0] expected,wire_sum,cellval;
     reset=1;@(negedge clk);@(negedge clk);reset=0;
     if(header)send({3'd7,GEN,13'd0,64'h2234101e00000000});
     expected='1;
     for(int j=0;j<n;j++)begin
       cellval=(j*109+n*173)^16'h4567;
       expected=update_crc(update_crc(expected,cellval[7:0]),cellval[15:8]);
       send({3'd0,GEN,13'(BASE+j),j==n-1,47'd0,cellval});
     end
     wait(dut.available);@(negedge clk);
     if(dut.fault || dut.public_size!=prefix+11+2*n)$fatal(1,"length");
     if({dut.buffer[prefix],dut.buffer[prefix+1],dut.buffer[prefix+2],dut.buffer[prefix+3]}!=={16'hffff,GEN})$fatal;
     if({dut.buffer[prefix+4],dut.buffer[prefix+5]}!=={3'd0,BASE} ||
        {dut.buffer[prefix+6],dut.buffer[prefix+7]}!==16'(n) ||
        {dut.buffer[prefix+8],dut.buffer[prefix+9]}!==expected || dut.buffer[prefix+10]!==8'(n-1))$fatal(1,"descriptor");
     if(header && {dut.buffer[0],dut.buffer[1],dut.buffer[2],dut.buffer[3]}!=={16'he000,GEN})$fatal;
     for(int j=0;j<n;j++)begin
       cellval=(j*109+n*173)^16'h4567;
       if({dut.buffer[prefix+12+2*j],dut.buffer[prefix+11+2*j]}!==cellval)$fatal(1,"payload");
     end
     wire_sum='1;for(int j=0;j<dut.public_size;j++)wire_sum=update_crc(wire_sum,dut.buffer[j]);
     if(wire_sum!==dut.public_crc)$fatal(1,"wire CRC");
     if(header && n==80)begin
       file_id=$fopen("literal.bin","wb");
       for(int j=0;j<dut.public_size;j++)$fwrite(file_id,"%c",dut.buffer[j]);
       $fclose(file_id);
     end
     runs++;
   end
   $display("PASS %0d block shapes, ordered cells, restored and wire CRCs",runs);$finish;
 end
 initial begin #5000000;$fatal(1,"timeout");end
endmodule
