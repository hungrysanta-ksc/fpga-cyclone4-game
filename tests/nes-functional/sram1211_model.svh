// SPDX-License-Identifier: MIT
// Uninitialized external SRAM, with the address split checked at its pins.
 wire hreq,hwe,hdone,qmem_done,soen,swen;
 wire [12:0] haddr;
 wire [7:0] hdata,hrdata,qmem_rdata;
 wire [18:0] ram_addr;
 tri [7:0] ram_data;
 reg [7:0] mem[0:16383];
 wire [13:0] index1211={ram_addr[14],ram_addr[12:0]};
 assign ram_data=!soen?mem[index1211]:8'hzz;
 nes_sram1211 scratch_port(.reset(reset||stop1211),.*);
 integer hwrites=0,hreads=0,qwrites=0,qreads=0,clashes1211=0,qwait=0,hwait=0,peak_q=0,peak_h=0;
 always @(posedge clk)begin
   if(!swen || !soen)begin
     if(!swen && !soen)$fatal(1,"SRAM contention");
     if(ram_addr[18:13]!=(scratch_port.queue?6'h3e:6'h3d))$fatal(1,"SRAM partition");
     if(scratch_port.queue && ram_addr[11:0]<12'h880)$fatal(1,"queue prefix");
     if(!swen)mem[index1211]<=ram_data;
   end
   if(reset || stop1211)begin
     if(!swen || !soen || hdone || qmem_done)$fatal(1,"STOP SRAM");
     qwait=0;hwait=0;
   end else begin
     if(hreq && qmem_req && scratch_port.phase==0)clashes1211++;
     qwait=qmem_req && !qmem_done ? qwait+1:0;
     hwait=hreq && !hdone ? hwait+1:0;
     if(qwait>peak_q)peak_q=qwait;
     if(hwait>peak_h)peak_h=hwait;
     if(hwait>7 || qwait>7)$fatal(1,"starvation %d %d",hwait,qwait);
     if(hdone)begin
       if(!hreq || ram_addr[12:0]!==haddr || hwe!==scratch_port.writing)$fatal(1,"history owner");
       if(hwe)hwrites++;else hreads++;
     end
     if(qmem_done)begin
       if(!qmem_req || ram_addr[12:0]!==qmem_addr || qmem_we!==scratch_port.writing)$fatal(1,"queue owner");
       if(qmem_we)qwrites++;else qreads++;
     end
   end
 end
