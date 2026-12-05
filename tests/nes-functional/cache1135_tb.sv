module cache1135_tb;
 bit clk,reset=1,cpu,ppu,rd,resp,ready,hint;
 bit [24:0] ca;
 bit [21:0] pa,ha,ra;
 bit [7:0] data;
 wire [7:0] cd[0:1],pd[0:1];
 wire [21:0] reqaddr[0:1];
 wire [11:0] flags[0:1];
 wire [1:0] cv,pv,safe,req,fault;
 int hits,grants;
`define PORTS(I) .clk(clk),.reset(reset),.cpumem_addr(ca),.ppumem_addr(pa), \
 .cpu_address_valid(cpu),.ppu_address_valid(ppu),.cpumem_read(cpu && rd),.ppumem_read(ppu && !rd), \
 .cpu_sample(1'b0),.ppu_sample(1'b0),.ppu_prefetch_valid(hint),.ppu_prefetch_address(ha), \
 .rom_response(resp),.rom_ready(ready),.rom_error(1'b0),.rom_data(data),.chr_plane1(~data), \
 .rom_response_address(ra),.cpu_data(cd[I]),.ppu_data(pd[I]),.cpu_valid(cv[I]),.ppu_valid(pv[I]), \
 .native_core_safe(safe[I]),.rom_request(req[I]),.rom_address(reqaddr[I]),.fault(fault[I]),.history_flags157(flags[I])
 nes_rom_original control(`PORTS(0));
 nes_rom_early device(`PORTS(1));
 bit pending;
 bit [21:0] last;
 initial begin
  for(int n=0;n<65536;n++)begin
   reset=(n%4096==0);
   if(reset)pending=0;
   {cpu,ppu,rd,hint,ready}=$urandom;
   if(n%4==0)ca=$urandom & 'h3ffff;
   if(n%32==1)ca=ca^'h20000;
   if(n%32==2)ca=ca|'h40000;
   if(n%5==0)pa='h200000+($urandom & 'h1ffff);
   ha='h200000+($urandom & 'h1ffff);
   resp=pending && ($urandom%3!=0);ra=last;data=ra[7:0]^ra[15:8]^ra[21:16];
   #5;clk=0;#4;
   if(n>0 && (flags[0]!==flags[1] || safe[0]!==safe[1] || cv[0]!==cv[1] || pv[0]!==pv[1] ||
    req[0]!==req[1] || reqaddr[0]!==reqaddr[1] || fault!==0 ||
    (cv[0] && cd[0]!==cd[1]) || (pv[0] && pd[0]!==pd[1])))$fatal(1,"cache mismatch %d",n);
   if(cv[0] && !resp)hits++;
   if(resp)pending=0;
   if(req[0])begin pending=1;last=reqaddr[0];grants++;end
   #1;clk=1;#1;
  end
  if(hits<1000 || grants<1000)$fatal(1,"coverage");
  $display("PASS 65536 cache comparisons, hits=%0d grants=%0d",hits,grants);
  $finish;
 end
endmodule
