// Select distinct extended-background and sprite banks. The physical log records
// the latter address; it does not identify the preceding extended-background bank.
reg window_test=0,enable_reader=0,sample=0;
reg [8:0] cycle=255;
wire [8:0] ppu_cycle=cycle;
wire mapper_sprite_fetch, sprite_load_en;
@WINDOW_WIRING@
wire wready,wresp,werror,wreq,valid_chr,wfault;
wire [21:0] waddr,wtag;
wire [7:0] wbyte,actual_chr;
wire [3:0] wcode;
wire [63:0] wcontext;
reg memclk=0;
initial begin if($test$plusargs("offset")) #2; forever #2.976 memclk=~memclk;end
nes_rom_early svc(.clk(clk),.reset(!enable_reader),.ppu_prefetch_valid(1'b0),.ppu_prefetch_address(22'd0),
 .cpu_address_valid(1'b1),.cpumem_addr(25'd0),.cpumem_read(1'b0),.cpu_sample(1'b0),
 .ppumem_addr(chr),.ppumem_read(1'b1),.ppu_address_valid(1'b0),.ppu_sample(sample),
 .ppu_valid(valid_chr),.ppu_data(actual_chr),.rom_ready(wready),.rom_request(wreq),.rom_address(waddr),
 .rom_response(wresp),.rom_error(werror),.rom_response_address(wtag),.rom_data(wbyte),
 .fault(wfault),.error_code(wcode),.fault_context(wcontext));
nes_rom_physical #(.READ_CYCLES(16),.HOLD_SOURCE_IN_CHECK(1)) reader(.clk(clk),.mem_clk(memclk),
 .reset(!enable_reader),.check_mode(1'b0),.check_request(1'b0),.check_address(22'd0),
 .rom_request(wreq),.rom_address(waddr),.rom_ready(wready),.rom_response(wresp),.rom_error(werror),
 .rom_response_address(wtag),.rom_data(wbyte),.psram_data(16'h5a5a));
task edge22; #22.727;clk=1;#22.727;clk=0;endtask
task window_check;
 reg [63:0] observed;
 begin
 independent_hint=0;serial=0;paused=0;ram_scan=0;state_write=0;fetch=0;sprite=0;wr=0;
 reset=1;tick();reset=0;
 write_reg('h5101,3);write_reg('h5104,1);write_reg('h5124,6);
 repeat(3)read_ppu('h2012);read_ppu('h23c0);read_ppu('h2012);write_reg('h5c12,'h2a);read_ppu('h2012);
 ppu='h100a;window_test=1;cycle=255;repeat(8)edge22();enable_reader=1;repeat(32)edge22();
 if(chr!==22'h22a00a || valid_chr!==1)$fatal(1,"BG cache setup %h",chr);
 cycle=256;repeat(3)edge22();sample=1;#1;observed=wcontext;edge22();sample=0;
 if($test$plusargs("old"))begin
   if(!wfault || wcode!=2 || chr!==22'h20180a || observed!==64'he30140301420180a)
     $fatal(1,"old boundary %h %h %d",observed,chr,wcode);
 end else if(wfault || !valid_chr || chr!==22'h22a00a || actual_chr!==8'h5a)$fatal(1,"BG deadline");
 cycle=257;repeat(12)edge22();if(chr!==22'h20180a)$fatal(1,"first sprite");
 cycle=320;#1;if(!$test$plusargs("old") && chr!==22'h20180a)$fatal(1,"last sprite");
 cycle=321;#1;if(chr!==22'h22a00a)$fatal(1,"first BG");
 $display("WINDOW observed=%h old=%b",observed,$test$plusargs("old"));
 end
endtask
