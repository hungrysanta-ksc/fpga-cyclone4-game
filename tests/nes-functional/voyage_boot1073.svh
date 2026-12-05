 reg [7:0] pattern[0:262143];
 wire core_reset=reset || !init_done;
 wire [7:0] buttons=0; wire [1:0] pad_clock; wire [2:0] pad_strobe;
 wire [7:0] pad_shift=0;
 wire battery=0,bw=0;wire [12:0] ba=0;wire [7:0] bv=0;wire accepted,rvalid;
 @CORE@
 integer fields=0, reads=0, status0=0,status1=0,products=0,visible=0,ex_writes=0;
 reg sampled=0;
 integer pixels;
 always @(posedge clk) begin
   sampled<=ce;
   if(!core_reset && sampled && fields==54 && line_no>=8 && line_no<232 && dot>=2 && dot<=257)begin
     if($isunknown(color))$fatal(1,"undefined pixel");
     $fwrite(pixels,"%c",{2'b0,color});
   end
 end
 reg [63:0] colors=0;
 reg [7:0] fa=0,fb=0;
 wire [15:0] mul=fa*fb;
 wire [15:0] addr=core.core.prg_addr;
 always @(posedge clk) if(!core_reset) begin
   if(core.core.cart_ce && core.core.prg_write) case(addr)
     16'h5205:fa<=core.core.prg_din;
     16'h5206:fb<=core.core.prg_din;
     default:if(addr[15:10]==6'h17) ex_writes++;
   endcase
   if(core.core.cart_ce && core.core.prg_read)case(addr)
     16'h5204:begin reads++;if(core.core.prg_dout_mapper==64)status1++;else if(core.core.prg_dout_mapper==0)status0++;else $fatal;end
     16'h5205,16'h5206:begin
       if(core.core.prg_dout_mapper!==(addr[0]?mul[7:0]:mul[15:8]))$fatal(1,"multiply");
       products++;
     end
   endcase
   if(ce && line_no<240 && dot<256)colors[color]<=1;
   if(ce && line_no==240 && dot==0) begin
     fields++;if($countones(colors)>=3)visible++;
     if(fields%10==0)$display("FIELD %0d colors %0d status %0d/%0d products %0d ExRAM writes %0d",fields,$countones(colors),status0,status1,products,ex_writes);
     colors<=0;
     if(fields>=55 && visible>=2 && status0 && status1 && products && ex_writes)begin
       $fclose(pixels);
       $display("PASS Voyage running CPU and PPU fields=%0d visible=%0d status=%0d/%0d products=%0d ExRAM writes=%0d",fields,visible,status0,status1,products,ex_writes);$finish;
     end
     if(fields>=65)$fatal(1,"opening not reached");
   end
 end
 integer fd;
 initial begin
   pixels=$fopen("core.pixels","wb");if(!pixels)$fatal;
   fd=$fopen("prg.bin","rb");if(!$fread(prg,fd))$fatal;$fclose(fd);
   fd=$fopen("chr.bin","rb");if(!$fread(pattern,fd))$fatal;$fclose(fd);
   repeat(8)@(negedge clk);reset=0;
 end
 initial begin repeat(30000000)@(posedge clk);$fatal(1,"clock timeout");end
endmodule
