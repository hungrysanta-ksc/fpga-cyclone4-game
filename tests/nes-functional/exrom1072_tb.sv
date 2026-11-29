module exrom1072_tb;
 reg clk=0,reset=1,wr=0;
 reg [15:0] cpu=0;
 reg [13:0] ppu=0;
 reg [7:0] d=0;
 wire [24:0] prg;
 wire [21:0] chr,preview;
 wire ce,page,allow;
 cart_top cart(.clk(clk),.reset(reset),.ce(1'b1),.cpu_ce(1'b1),.prg_ain(cpu),.prg_read(!wr),
   .prg_write(wr),.prg_din(d),.chr_ain_orig(ppu),.game148_hint_logic(ppu),.chr_read(1'b1),
   .chr_write(1'b0),.prg_aout(prg),.prg_allow(allow),.chr_aout(chr),.vram_ce(ce),.vram_a10(page),
   .game148_hint_physical(preview),.SaveStateBus_load(1'b0),.SaveStateBus_wren(1'b0),
   .Savestate_MAPRAMactive(1'b0),.Savestate_MAPRAMWrEn(1'b0));
 task tick; #2;clk=1;#2;clk=0;#1;endtask
 integer fd,k,a,v,count=0,writes=0;
 string trace;
 initial begin
   tick();reset=0;
   if(!$value$plusargs("trace=%s",trace))$fatal;
   fd=$fopen(trace,"r");if(!fd)$fatal;
   while($fscanf(fd,"%d %h %h\n",k,a,v)==3) begin
     cpu=a;ppu=a;d=v;wr=k==0;#1;
     case(k)
       0:begin tick();wr=0;writes++;end
       1:if(!allow || prg!==25'(v))$fatal(1,"ROM %h %h %h",a,v,prg);
       2:if(ce || chr!==22'('h200000+v) || preview!==chr)$fatal(1,"CHR %h %h %h",a,v,chr);
       3:if(!ce || {page,ppu[9:0]}!==11'(v))$fatal(1,"NT %h %h %h",a,v,page);
       4:if(!allow || prg!==25'('h3c0000+v))$fatal(1,"battery %h %h %h",a,v,prg);
       default:$fatal(1,"unexpected address class %d",k);
     endcase
     if(k!=0)count++;
   end
   if(writes==0 || count!=360*(4+8+4+1))$fatal(1,"counts %d %d",writes,count);
   $display("PASS Tenchi2 MMC5 pins %0d writes %0d address checks",writes,count);$finish;
 end
endmodule
