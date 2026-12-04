module mixed_irq1068_tb;
 reg clk=0, reset=1, write_cpu=0;
 reg [15:0] cpu=0;
 reg [7:0] data=0;
 reg [13:0] ppu=0;
 wire irq;
 cart_top cart(.clk(clk),.ce(1'b1),.cpu_ce(1'b1),.reset(reset),.prg_ain(cpu),.prg_din(data),
   .prg_read(!write_cpu),.prg_write(write_cpu),.chr_ain_orig(ppu),.irq(irq),
   .paused(1'b0),.SaveStateBus_load(1'b0),.SaveStateBus_rst(reset));
 task tick; #2;clk=1;#2;clk=0;#1; endtask
 task put(input logic [15:0] address,input logic [7:0] value);
   cpu=address;data=value;write_cpu=1;tick();write_cpu=0;tick();
 endtask
 task rise(input integer low_ticks);
   ppu=0;repeat(low_ticks)tick();ppu=14'h1000;tick();
 endtask
 initial begin
   repeat(4)tick();reset=0;
   put(16'he000,0);put(16'hc000,2);put(16'hc001,0);put(16'he001,0);
   rise(5);if(irq!==0)$fatal(1,"reload");
   rise(1);if(irq!==0)$fatal(1,"short A12 pulse");
   rise(5);if(irq!==0)$fatal(1,"premature IRQ");
   rise(5);if(irq!==1)$fatal(1,"missing IRQ");
   put(16'he000,0);if(irq!==0)$fatal(1,"IRQ acknowledge");
   repeat(4)rise(5);if(irq!==0)$fatal(1,"disabled IRQ");
   $display("PASS mixed MMC3 A12 filter, reload, decrement, acknowledge and disable");$finish;
 end
endmodule
