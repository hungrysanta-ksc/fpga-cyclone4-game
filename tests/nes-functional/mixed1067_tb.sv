module mixed1067_tb #(parameter MAPPER=191,EXPECTED_READS=2880);
 localparam MIXED = MAPPER==191 || MAPPER==192;
 localparam RAM_BASE = MAPPER==191 ? 'h220000 : MAPPER==192 ? 'h202000 : 'h200000;
 localparam RAM_BYTES = MAPPER==191 ? 2048 : 4096;
 reg clk=0, reset=1, write_cpu=0, preview=0, write_ppu=0, paused=0, sr=0, sw=0;
 reg [15:0] cpu=0;
 reg [13:0] ppu=0;
 reg [7:0] data=0, state_byte=0;
 reg [24:0] state_address=0;
 wire [24:0] pa;
 wire [21:0] ca,pred;
 wire allow,ready,accepted,rvalid,dirty;
 wire [7:0] q, state_q;
 cart_top cart(.clk(clk),.ce(1'b1),.cpu_ce(1'b1),.reset(reset),.prg_ain(cpu),.prg_din(data),
    .prg_read(!write_cpu),.prg_write(write_cpu),.game158_preview_write(preview),
    .chr_ain_orig(ppu),.game148_hint_logic(ppu),.chr_aout(ca),.game148_hint_physical(pred),
    .prg_aout(pa),.chr_allow(allow),.paused(paused),.SaveStateBus_load(1'b0));
 if(MIXED) begin
   nes_checkpoint_memory mem(.clk(clk),.reset(reset),.paused(paused),.init_done(ready),
      .cpumem_addr(25'd0),.cpumem_write(1'b0),.cpumem_dout(8'd0),
      .ppumem_addr(ca),.ppumem_write(write_ppu && allow),.ppumem_dout(data),
      .external_ppu_data(8'hdb),.ppumem_din(q),.chr_changed(dirty),
      .state_read(sr),.state_write(sw),.state_address(state_address),.state_wdata(state_byte),
      .state_rvalid(rvalid),.state_accepted(accepted),.state_rdata(state_q));
 end
 task tick; #2;clk=1;#2;clk=0;#1; endtask
 task put(input int address,value);
    cpu=address;data=value;write_cpu=1;preview=1;tick();write_cpu=0;preview=0;tick();
 endtask
 task bank(input int number);
    put('h8000,2); put('h8001,number);
 endtask
 task check_memory;
    integer tag;
    begin
     for(int b=0;b<256;b++)begin
       put('h8000,2);cpu='h8001;data=b;ppu='h1123;preview=1;write_cpu=1;#1;
       tag = MAPPER==191 && b>=128 ? 128+(b%2) : b;
       if(pred!==('h200123+(tag<<10)))$fatal(1,"write preview bank=%d tag=%h",b,pred);
       tick();preview=0;write_cpu=0;#1;
       if(ca!==pred || allow!==(MAPPER==191 ? b>=128 : b>=8 && b<=11))$fatal(1,"live %d",b);
     end
     bank(MAPPER==191 ? 128 : 8);ppu='h1123;data='h4a;write_ppu=1;#1;
     if(!dirty)$fatal;tick();write_ppu=0;tick();if(q!==8'h4a)$fatal(1,"live write");
     bank(MAPPER==191 ? 130 : 9);tick();
     if(q!==(MAPPER==191 ? 8'h4a : 8'h00))$fatal(1,"page mirroring");
     bank(0);write_ppu=1;data='h55;#1;if(dirty || allow || q!==8'hdb)$fatal(1,"ROM write");
     tick();write_ppu=0;paused=1;state_address='h200123;sr=1;#1;if(!accepted)$fatal;
     tick();if(!rvalid || state_q!==8'h4a)$fatal(1,"paused read");
     sr=0;sw=1;state_byte='h71;tick();sw=0;paused=0;
     bank(MAPPER==191 ? 128 : 8);tick();if(q!==8'h71)$fatal(1,"restore");
     paused=1;state_address='h200000+RAM_BYTES;sw=1;#1;if(accepted)$fatal(1,"range");
     reset=1;tick();sw=0;paused=0;reset=0;repeat(8193)tick();
     bank(MAPPER==191 ? 128 : 8);tick();if(q!==0)$fatal(1,"cold scrub");
    end
 endtask
 int fd,kind,address,value,reads=0,writes=0;
 string path;
 initial begin
   tick();reset=0;if(MIXED)repeat(8193)tick();
   if(!$value$plusargs("trace=%s",path))$fatal;
   fd=$fopen(path,"r");if(!fd)$fatal;
   while($fscanf(fd,"%h %h %h",kind,address,value)==3)begin
     case(kind)
       0:begin put(address,value);writes++;end
       1:begin cpu=address;#1;if(pa!==value)$fatal(1,"PRG %h got %h expected %h after %d writes",cpu,pa,value,writes);reads++;end
       2,4:begin ppu=address;#1;
         if(ca!==((kind==4?RAM_BASE:'h200000)+value) || pred!==ca || allow!==(kind==4))
           $fatal(1,"CHR kind=%d ppu=%h ca=%h pred=%h allow=%b expected offset=%h after %d writes",kind,ppu,ca,pred,allow,value,writes);
         reads++;end
       3:begin ppu=address;#1;if(ca!==('h3a0000+value))$fatal(1,"NT %h got %h expected %h",ppu,ca,value);reads++;end
       default:$fatal;
     endcase
   end
   if(reads!=EXPECTED_READS || !writes)$fatal(1,"incomplete");
   if(MAPPER==192 && EXPECTED_READS==1200)begin
     // The slot trace changes the upper half of a 2 KiB CHR bank during
     // sprite fetch. Inspect prediction and committed pins before cart CE.
     put('h8000,'h81);put('h8001,'h64);
     cpu='h8001;data='h26;write_cpu=1;preview=1;ppu='h1fff;#1;
     if(pred!==22'h209fff || ca!==22'h2197ff)$fatal(1,"pending high plane");
     ppu='h1ff7;#1;
     if(ca!==22'h2197f7 || pred!==22'h209ff7)$fatal(1,"sample before commit");
     tick();preview=0;write_cpu=0;#1;
     if(ca!==22'h209ff7 || ca!==pred)$fatal(1,"committed low plane");
     $display("PASS slot pending $8001: old high 209fff vs demanded low 2197f7 before CE");
   end
   if(MIXED)check_memory();
   $display("PASS mapper=%0d writes=%0d reference_addresses=%0d",MAPPER,writes,reads);$finish;
 end
endmodule
