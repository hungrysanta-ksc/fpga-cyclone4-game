// Drive mapper register writes while the common ROM service holds a CHR read.
module fire165_pending1081;
 reg clk=0, reset=1, we=0, fetch=0, reply=0, access_end=0;
 reg [15:0] cpu=0;
 reg [13:0] ppu=14'h123;
 reg [7:0] value=0, reply_data=0;
 reg [21:0] reply_address=0;
 wire [21:0] mapped, request_address;
 wire writable, request, valid, fault;
 wire [7:0] q;
 cart_top cart(.clk(clk),.reset(reset),.ce(1'b1),.cpu_ce(1'b1),.paused(1'b0),
   .prg_ain(cpu),.prg_din(value),.prg_write(we),.prg_read(!we),.ppu_access_end(access_end),
   .chr_ain_orig(ppu),.chr_read(fetch),.chr_write(1'b0),.chr_aout(mapped),.chr_allow(writable),
   .game148_hint_logic(ppu),.game158_preview_write(1'b0),.Savestate_MAPRAMAddr(13'd0),
   .SaveStateBus_Adr(10'd0),.SaveStateBus_Din(64'd0),
   .SaveStateBus_rst(1'b0),.SaveStateBus_load(1'b0),.SaveStateBus_wren(1'b0));
 nes_rom_early service(.clk(clk),.reset(reset),
   .ppu_prefetch_valid(1'b0),.ppu_prefetch_address(22'd0),
   .cpu_address_valid(1'b0),.cpumem_addr(25'h380000),.cpumem_read(1'b0),.cpu_sample(1'b0),
   .ppu_address_valid(fetch),.ppumem_addr(mapped),.ppumem_read(fetch),.ppu_sample(1'b0),
   .rom_ready(1'b1),.rom_request(request),.rom_address(request_address),
   .rom_response(reply),.rom_error(1'b0),.rom_response_address(reply_address),
   .rom_data(reply_data),.ppu_data(q),.ppu_valid(valid),.fault(fault));

 task tick;
   #2; clk=1; #2; clk=0; #1;
   if(fault !== 0)$fatal(1,"ROM fault, code %d",service.error_code);
 endtask
 task write_reg(input int addr,v);
   cpu=addr; value=v; we=1; tick(); we=0;
 endtask
 task expect_req(input logic yes,input logic [21:0] address);
   #1;
   if(request !== yes || request_address !== address)
     $fatal(1,"request=%b at %h expected %b at %h",request,request_address,yes,address);
 endtask
 initial begin
   tick(); reset=0;
   write_reg('h8000,0); write_reg('h8001,4);
   write_reg('h8000,1); write_reg('h8001,8);
   // The MMC2 trigger itself uses the old page. Its following mapping changes
   // while the corresponding physical ROM request is still in flight.
   ppu='hfe8; fetch=1; access_end=1; expect_req(1,'h201fe8);
   tick(); access_end=0;
   if(mapped !== 'h202fe8 || valid !== 0)$fatal(1,"trigger response identity");
   expect_req(0,'h201fe8);
   reply=1; reply_address='h201fe8; reply_data=8'ha5;
   expect_req(1,'h202fe8);
   if(valid !== 0)$fatal(1,"old response used for new page");
   tick(); reply=0;
   // Switch R1 to RAM before the new ROM read returns. At the RAM window
   // the ROM service must remain silent even when an old physical reply arrives.
   write_reg('h8001,0);
   if(mapped !== 'h220fe8 || writable !== 1 || valid !== 0)$fatal(1,"ROM to RAM");
   reply=1; reply_address='h202fe8; reply_data=8'h5a;
   expect_req(0,'h202fe8);
   if(valid !== 0)$fatal(1,"RAM consumed ROM reply");
   tick(); reply=0;
   write_reg('h8001,4);
   if(valid !== 1 || q !== 8'ha5)$fatal(1,"old immutable page");
   write_reg('h8001,8);
   if(valid !== 1 || q !== 8'h5a)$fatal(1,"new immutable page");
   $display("PASS mapper165 outstanding ROM/ROM, ROM/RAM and both immutable tags");
   $finish;
 end
endmodule
