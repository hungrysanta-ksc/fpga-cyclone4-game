// SPDX-License-Identifier: MIT
module tb_shift1473;
 bit clk,reset,core_reset,cpu_sample,rom_fault,history_enable180,pad_event,fault_trigger;
 bit SPI_SS,SPI_SCK,SPI_MOSI;
 bit [95:0] history_sample157;
 bit [7:0] pad_buttons;
 bit [3:0] rom_error;
 bit [63:0] ppu_fault_state154,fault_context;
 bit accepted1034,group1034,trace_cancel,first905,ret905,writer903,reader903,ready903,snap903,kind903;
 bit active,pawr_n,tr_head,tr_section,tr_retired,read_n,write_n,romsel_n,bus_drive;
 bit [7:0] units905,port_id,tr_data,tr_op,data_in;
 bit [2:0] evt905;
 bit [31:0] token903;
 bit [15:0] tr_gen;
 bit [23:0] address;
 wire [45:0] a,b;
 nes_run_observer134_ref r0(.selected(a[0]),.miso(a[1]),.*);
 nes_run_observer134 r1(.selected(b[0]),.miso(b[1]),.*);
 nes_screen_status151_ref s0(.selected(a[2]),.miso(a[3]),.menu_status(a[11:4]),
  .offer_phase(a[12]),.sampled_bus(a[44:13]),.receive_write(a[45]),.*);
 nes_screen_status151 s1(.selected(b[2]),.miso(b[3]),.menu_status(b[11:4]),
  .offer_phase(b[12]),.sampled_bus(b[44:13]),.receive_write(b[45]),.*);
 integer ticks,ones,zeros;
 task automatic tick;
   {cpu_sample,core_reset,active,tr_head,tr_data,data_in,pad_event}=$urandom;
   #2;clk=1;#2;clk=0;#1;
   if(a!==b)$fatal(1,"snapshot %0d %h %h",ticks,a,b);
   if(a[0] || a[2])begin
     if(a[0]?a[1]:a[3])ones++;else zeros++;
   end
   ticks++;
 endtask
 task automatic send(input bit[7:0] cmd,input integer length,delay);
   SPI_SS=0;repeat(9)tick();
   for(int n=0;n<length;n++)begin
     SPI_MOSI=n<8?cmd[7-n]:$urandom_range(1);
     repeat(delay)tick();SPI_SCK=1;repeat(delay)tick();SPI_SCK=0;repeat(delay)tick();
   end
   SPI_SS=1;repeat(10)tick();
 endtask
 initial begin
   SPI_SS=1;reset=1;read_n=1;write_n=1;romsel_n=1;
   ticks=0;ones=0;zeros=0;
   repeat(5)tick();reset=0;
   for(int i=0;i<256;i++)begin
     fault_context={$urandom,$urandom};ppu_fault_state154={$urandom,$urandom};rom_error=$urandom;
     fault_trigger=1;rom_fault=1;tick();fault_trigger=0;rom_fault=0;
     send(i,88,3);
     send(8'h70+(i%11),i%78,2);
     if(i%16==15)begin reset=1;tick();reset=0;end
   end
   for(int i=0;i<11;i++)send(8'h70+i,280,5);
   if(ones<500 || zeros<500)$fatal(1,"coverage");
   $display("PASS snapshot ticks=%d high=%d low=%d",ticks,ones,zeros);$finish;
 end
endmodule
