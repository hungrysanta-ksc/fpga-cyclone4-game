// Physical CHR destinations from Mesen, in original CPU register order.
module map1160;
 bit clk,reset=1,wr;
 reg [15:0] ca;
 reg [13:0] pa;
 reg [7:0] val;
 wire [21:0] ppu;
 wire [24:0] cpu;
 cart_top cart(.clk(clk),.ce(1'b1),.paused(1'b0),.reset(reset),.prg_ain(ca),.prg_write(wr),
  .prg_read(1'b0),.prg_din(val),.prg_aout(cpu),.chr_ain_orig(pa),.chr_aout(ppu),
  .render(1'b0),.SaveStateBus_load(1'b0),.SaveStateBus_wren(1'b0),.Savestate_MAPRAMactive(1'b0));
 integer fd,i,n,regs,writes;
 reg [255:0] seen;
 reg [31:0] row;
 initial begin
   fd=$fopen("ports.hex","r");
   if(!fd)$fatal(1,"ports");
   #2 clk=1;#2 clk=0;reset=0;
   regs=0;writes=0;seen=0;
   while(!$feof(fd))begin
     n=$fscanf(fd,"%h\n",row);
     if(n!=1)$fatal(1,"short trace");
     ca=row[23:8];val=row[7:0];wr=ca>=16'h5100;
     pa={1'b0,ca[2:0],writes[9:0]};
     #2 clk=1;#2 clk=0;
     if(wr)regs++;
     else begin
       if(ppu!=={4'h8,val,pa[9:0]})$fatal(1,"write %d slot %d page %h rtl %h",writes,ca[2:0],val,ppu);
       writes++;seen[val]=1;
     end
   end
   if(!(&seen) || regs==0 || writes<262144)$fatal(1,"coverage");
   $display("PASS mapper %0d register writes, %0d pattern destinations, 256 pages",regs,writes);
   $finish;
 end
endmodule
