// Replay ordered CPU mapper writes and PPU latch triggers up to two chapter-one
// fields. The expected addresses are independently translated by Mesen.
module fire1081_chapter;
 reg clk=0, reset=1, writing=0, ppu_end=0;
 reg [15:0] cpu_address=0;
 reg [13:0] ppu_address=0;
 reg [7:0] cpu_data=0;
 wire [21:0] physical;
 wire writable;
 cart_top cart(.clk(clk),.reset(reset),.ce(1'b1),.cpu_ce(1'b1),.paused(1'b0),
   .prg_ain(cpu_address),.prg_din(cpu_data),.prg_write(writing),.prg_read(1'b0),
   .ppu_access_end(ppu_end),.chr_ain_orig(ppu_address),.chr_read(1'b1),
   .chr_write(1'b0),.chr_aout(physical),.chr_allow(writable),
   .game148_hint_logic(ppu_address),.game158_preview_write(1'b0),
   .Savestate_MAPRAMAddr(13'd0),.SaveStateBus_Adr(10'd0),.SaveStateBus_Din(64'd0),
   .SaveStateBus_rst(1'b0),.SaveStateBus_load(1'b0),.SaveStateBus_wren(1'b0));

 task tick(); #1;clk=1;#1;clk=0;endtask
 string filename;
 int fd,kind,address,argument,field,registers=0,history=0;
 int reads[2]='{0,0},ram[2]='{0,0};
 int field_count=0, field_reads=0;
 initial begin
   if(!$value$plusargs("trace=%s",filename))$fatal(1,"missing +trace");
   fd=$fopen(filename,"r"); if(!fd)$fatal(1,"trace unavailable");
   tick();reset=0;
   while($fscanf(fd,"%d %h %h",kind,address,argument)==3)begin
     case(kind)
       0: begin
         cpu_address=address;cpu_data=argument;writing=1;tick();writing=0;
         registers++;
       end
       1,2: begin
         ppu_address=address;#1;
         if(kind==2)begin
           if(physical!==22'(argument) || writable!==(argument>=22'h220000))
             $fatal(1,"field %0d CHR %04h physical %06h expected %06h",field,address,physical,argument);
           reads[field==600]++;
           field_reads++;
           if(writable)ram[field==600]++;
         end else history++;
         ppu_end=1;tick();ppu_end=0;
       end
       3: begin
          if($test$plusargs("battle") && field_count>0 && field_reads<1000)$fatal(1,"empty field %d",field);
          field=address;field_count++;field_reads=0;
       end
       default:$fatal(1,"bad event type %0d",kind);
     endcase
   end
   $fclose(fd);
   if($test$plusargs("battle"))begin
     if(field_count!=4 || field_reads<1000 || field!=240 || history==0 || registers<16 || reads[0]!=80976)
       $fatal(1,"incomplete battle tape");
     $display("PASS Fire Emblem battle map %0d reads across 4 fields, %0d writes",reads[0],registers);
   end else begin
     if(registers!=9173 || history==0 || reads[0]!=20244 || reads[1]!=20269 ||
        ram[0]!=0 || ram[1]!=4489)$fatal(1,"incomplete chapter trace %d/%d/%d/%d/%d",registers,reads[0],reads[1],ram[0],ram[1]);
     $display("PASS Chapter 1 CHR pins: map %0d, dialogue %0d (%0d RAM), %0d mapper writes",reads[0],reads[1],ram[1],registers);
   end
   $finish;
 end
endmodule
