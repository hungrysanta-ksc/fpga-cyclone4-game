// The remainder of the fixture is the shared READ16 PSRAM and bus checker.
`timescale 1ns/1ps
module mmc3_boot1071;
 reg clk=0,reset=1;
 always #22.727 clk=!clk;
 reg [7:0] prg[0:262143],pattern[0:131071];
 integer fd,n;
 wire [24:0] ca;
 wire [21:0] pa;
 wire [7:0] cd,pd,cq,pq,cpu_rom_data,ppu_rom_data;
 wire init_done,cr,cw,pr,pw,ce;
 wire [8:0] line_no,dot;
 wire core_reset=reset || !init_done;
 nes_probe core(.clk(clk),.cold_reset(core_reset),.reset_nes(core_reset),.chr_32k(1'b0),
   .joypad1_data(5'd0),.joypad2_data(5'd0),.native_oam_address(8'd0),
   .cpumem_addr(ca),.cpumem_read(cr),.cpumem_write(cw),.cpumem_dout(cd),.cpumem_din(cq),
   .ppumem_addr(pa),.ppumem_read(pr),.ppumem_write(pw),.ppumem_dout(pd),.ppumem_din(pq),
   .cycle(dot),.scanline(line_no),.tap_ce(ce));
 nes_local_memory mem(.clk(clk),.reset(reset),.native_nt_address(11'd0),
   .cpumem_addr(ca),.cpumem_write(cw),.cpumem_dout(cd),.cpumem_din(cq),
   .ppumem_addr(pa),.ppumem_write(pw),.ppumem_dout(pd),.ppumem_din(pq),
   .external_cpu_data(cpu_rom_data),.external_ppu_data(ppu_rom_data),.init_done(init_done));
