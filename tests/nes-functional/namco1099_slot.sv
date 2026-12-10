// Exercise the synthesized file geometry in both directions. Only model
// the SPI word transfer. Check every byte address against independent bases.
module namco1099_slot;
 bit clk,rst=1,save,load,push,done;
 bit [7:0] din;
 wire busy,issue,rnw,wr,rd,loaded;
 wire [25:0] file_addr;
 wire [24:0] ram_addr;
 wire [2:0] kind;
 wire [7:0] w;
 wire [63:0] q;
 logic [63:0] disk[0:1648];
 integer n=0,bytes=0;
 function automatic [7:0] value(input int a);
  return a^(a>>8)^(a>>16)^'h5a;
 endfunction
 function automatic int origin(input int k);
  case(k)
   0,1:return 0;
   2:return 'h200000;
   3:return 'h3a0000;
   4:return 'h380000;
   5:return 'h3c0000;
   default:return -1;
  endcase
 endfunction
 function automatic int first(input int k);
  case(k)
   0:return 65;
   1:return 97;
   2:return -1;
   3:return 113;
   4:return 369;
   5:return 625;
   default:return -1;
  endcase
 endfunction
 savestates dut(.clk(clk),.reset_in(rst),.increaseSSHeaderCount(1'b0),.load_done(loaded),
  .load(load),.save(save),.savestate_address(58720256),.savestate_busy(busy),.paused(1'b1),
  .BUS_Dout(64'd0),.Save_RAMAddr(ram_addr),.Save_RAMRdEn(rd),.Save_RAMWrEn(wr),
  .Save_RAMWriteData(w),.Save_RAMReadData(value(ram_addr)),.Save_RAMType(kind),
  .bus_out_Din(q),.state_push(push),.state_byte(din),.bus_out_Dout(q),
  .bus_out_Adr(file_addr),.bus_out_ena(issue),.bus_out_rnw(rnw),.bus_out_done(done));
 task tick; #1;clk=1;#1;clk=0;endtask
 task walk(input bit restoring);
   integer i,j,expected;
   n=0;bytes=0;save=!restoring;load=restoring;tick();load=0;save=0;
   while(busy)begin
    if(issue)begin
     i=(file_addr-58720256)>>1;
     if(i!==(restoring?n:(n+1)%1649) || rnw!==restoring)$fatal(1,"index %d at %d",i,n);
     if(restoring)begin
      push=1;for(j=0;j<8;j++)begin din=disk[i][8*j+:8];tick();end
      push=0;
     end else begin
      disk[i]=q;
      if(i>=65 && kind==2)$fatal;
      if(i>=65)for(j=0;j<8;j++)begin
       expected=origin(kind)+8*(i-first(kind))+j;
       if(q[8*j+:8]!==value(expected))$fatal(1,"word %d region %d byte %d",i,kind,j);
      end
     end
     done=1;n++;
    end
    if(wr && kind<=5)begin
     expected=origin(kind)+bytes+8*(65-first(kind));
     if(ram_addr!==expected || w!==value(expected))$fatal(1,"RAM %h expected %h byte %d",ram_addr,expected,bytes);
     bytes++;
    end
    tick();done=0;
   end
   if(n!=1649 || disk[0][63:32]!==3298 || (restoring && (bytes!=12672 || !loaded)))$fatal(1,"word count %d bytes %d",n,bytes);
 endtask
 initial begin
   tick();rst=0;walk(0);walk(1);$display("PASS slot 1649 words 12672 RAM bytes");$finish;
 end
 initial #5000000 $fatal(1,"timeout");
endmodule
