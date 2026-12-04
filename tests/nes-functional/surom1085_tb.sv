module surom1085_tb;
 reg clk=0, reset=1, wr=0, restore=0;
 reg [15:0] cpu=0;
 reg [13:0] ppu=0;
 reg [7:0] data=0;
 reg [63:0] snapshot=0;
 wire [24:0] prg;
 wire [21:0] chr, hint;
 wire allow;
 cart_top cart(.clk(clk),.ce(1'b1),.reset(reset),.prg_ain(cpu),.prg_write(wr),
   .prg_din(data),.chr_ain_orig(ppu),.game148_hint_logic(ppu),.game158_preview_write(1'b0),
   .prg_aout(prg),.prg_allow(allow),.chr_aout(chr),.game148_hint_physical(hint),
   .SaveStateBus_Adr(10'd32),.SaveStateBus_Din(snapshot),
   .SaveStateBus_load(restore),.SaveStateBus_wren(restore));
 task tick; #2;clk=1;#2;clk=0;#1; endtask
 task serial(input int a,v);
   for(int i=0;i<5;i++)begin
     wr=0;tick();cpu=a;data=v>>i;wr=1;tick();
   end
   wr=0;
 endtask
 int fd,kind,a,v,t,last=-10,writes=0,rom=0,ram=0,patterns=0,halves=0;
 initial begin
   tick();reset=0;
   fd=$fopen("ff1.trace","r");if(!fd)$fatal;
   while($fscanf(fd,"%h %h %h %h",kind,a,v,t)==4)begin
     case(kind)
       0:if(a>=16'h8000)begin
         if(t<=last)$fatal;
         if(t!=last+1)begin wr=0;tick();end
         cpu=a;data=v;wr=1;tick();wr=0;last=t;writes++;
       end
       1:begin cpu=a;#1;
         if(prg!==v || !allow)$fatal(1,"PRG frame %d %h got %h expected %h",t,cpu,prg,v);
         halves|=1<<prg[18];rom++;
       end
       3:begin ppu=a;#1;
         if(chr!==('h200000|v) || hint!==chr)$fatal(1,"CHR frame %d %h got %h expected %h",t,ppu,chr,v);
         patterns++;
       end
       4:begin cpu=a;#1;
         if(prg!==('h3c0000|v) || !allow)$fatal(1,"battery frame %d %h %h",t,prg,v);
         ram++;
       end
       5:continue;
       default:$fatal;
     endcase
   end
   $fclose(fd);
   if(!writes || rom!=14400 || ram==0 || patterns!=28800 || halves!=3)$fatal;
   serial('h8000,'h1c);serial('ha000,'h04);serial('hc000,'h18);serial('he000,2);
   snapshot=cart.mapper_state;
   reset=1;tick();reset=0;restore=1;tick();restore=0;
   for(int i=0;i<2;i++)begin
     ppu=i<<12;cpu='h8123;#1;if(prg!==(i<<18|'h8123))$fatal;
     cpu='h6123;#1;if(prg!==25'h3c0123 || !allow)$fatal;
   end
   $display("PASS SUROM writes=%0d ROM=%0d CHR=%0d RAM=%0d halves=%0d",writes,rom,patterns,ram,halves);
   $finish;
 end
endmodule
