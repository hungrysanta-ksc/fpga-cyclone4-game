// Pin-level oracle for the 512 KiB PRG / 128 KiB CHR mapper-165 board.
module fire165_pins1081;
 reg clk=0, reset=1, cpu_write=0, access_end=0, load=0, paused=0, preview=0;
 reg [15:0] cpu=0;
 reg [13:0] ppu=0, hint=0;
 reg [7:0] data=0;
 reg [9:0] state_addr=0;
 reg [2:0] lane=0;
 reg [63:0] state_in=0, words[3];
 wire [63:0] state_out;
 wire [21:0] actual, predicted;
 wire [24:0] prg;
 wire writable, nt, nt_a10, cpu_allowed;
 cart_top cart(.clk(clk),.reset(reset),.ce(1'b1),.cpu_ce(1'b1),.paused(paused),
   .prg_ain(cpu),.prg_din(data),.prg_write(cpu_write),.prg_read(!cpu_write),
   .prg_allow(cpu_allowed),.prg_aout(prg),.ppu_access_end(access_end),
   .chr_ain_orig(ppu),.chr_read(1'b1),.chr_write(1'b0),.chr_aout(actual),.chr_allow(writable),
   .vram_ce(nt),.vram_a10(nt_a10),.game148_hint_logic(hint),
   .game158_preview_write(preview),.game148_hint_physical(predicted),
   .Savestate_MAPRAMAddr({10'd0,lane}),.SaveStateBus_Adr(state_addr),.SaveStateBus_Din(state_in),
   .SaveStateBus_Dout(state_out),.SaveStateBus_rst(1'b0),.SaveStateBus_load(load),.SaveStateBus_wren(load));

 int banks[8];
 bit latch[2];
 int checks=0;
 task tick; #2; clk=1; #2; clk=0; #1; endtask
 task put(input int address,value);
   cpu=address; data=value; cpu_write=1; tick(); cpu_write=0;
 endtask
 task bank(input int r,v);
   put('h8000,r); put('h8001,v); banks[r]=v;
 endtask
 function automatic int reg_for(input int a);
   return a & 'h1000 ? (latch[1] ? 4 : 2) : (latch[0] ? 1 : 0);
 endfunction
 function automatic int phys(input int a,v);
   return (v==0 ? 'h220000 : 'h200000+(((v>>2)&31)<<12))+(a&'hfff);
 endfunction
 task check_pattern(input int a,b);
   ppu=a; hint=b; #1;
   if (actual!==22'(phys(a,banks[reg_for(a)])) ||
       predicted!==22'(phys(b,banks[reg_for(b)])) || writable!==(banks[reg_for(a)]==0))
      $fatal(1,"pattern/hint mismatch %h %h got %h %h WE=%b latch=%b expected=%b%b R0=%h R1=%h live=%h",a,b,actual,predicted,writable,cart.mapper.sh2_latch,latch[1],latch[0],cart.mapper.chr_bank_0,cart.mapper.chr_bank_1,cart.mapper.live_page);
   checks++;
 endtask
 task fetch(input int a);
   check_pattern(a,a); access_end=1; tick(); access_end=0;
   case(a & 'h2ff8)
     'hfd0:latch[(a>>12)&1]=0;
     'hfe8:latch[(a>>12)&1]=1;
   endcase
   check_pattern(a,a^'h1000);
 endtask
 initial begin
   tick(); reset=0;
   for(int r=0;r<6;r++) bank(r,4*(r+1));
   // A speculative address on either bus must not advance a latch.
   for(int a=0;a<'h2000;a++)begin check_pattern(a,'h1fff-a); tick(); end
   // Trigger aliases and the adjacent non-triggering addresses.
   for(int half=0;half<2;half++)for(int n=0;n<8;n++)begin
     fetch(half*4096+'hfe8+n); fetch(half*4096+'hfd8+n);
     fetch(half*4096+'hfd0+n); fetch(half*4096+'hfe0+n);
   end
   // All byte values, both pattern tables and both latch choices. Zero maps
   // to shared writable RAM; nonzero 1..3 select the first read-only ROM page.
   for(int sel=0;sel<4;sel++)begin
     fetch((sel&1)?'hfe8:'hfd0); fetch((sel&2)?'h1fe8:'h1fd0);
     for(int v=0;v<256;v++)begin
       bank(reg_for(0),v); bank(reg_for('h1000),255-v);
       check_pattern('hfff,'h1000); check_pattern('h1fff,0);
     end
   end
   // Save and reapply all mapper words through the actual lane interface.
   fetch('hfd0); fetch('h1fe8);
   bank(0,0); bank(1,12); bank(2,128); bank(4,31);
   // Pending $8001 changes the selected fetch hint before the CPU write
   // retires. Its live CHR read must still use the former ROM bank.
   cpu='h8001; data=0; cpu_write=1; preview=1; ppu='h1abc; hint=ppu; #1;
   if(actual!==22'(phys(ppu,31)) || predicted!==22'h220abc || writable)
     $fatal(1,"premature committed bank or stale prediction %h %h",actual,predicted);
   tick(); cpu_write=0; preview=0; banks[4]=0; check_pattern(ppu,hint);
   bank(4,31);
   paused=1;
   for(int w=0;w<3;w++)for(int i=0;i<8;i++)begin
     state_addr=32+w; lane=i; #1; words[w][8*i+:8]=state_out[7:0];
   end
   if(words[2][51:50]!==2'b10)$fatal(1,"saved latch %h",words[2]);
   paused=0; fetch('hfe8);fetch('h1fd0);
   put('h8000,0);put('h8001,40); put('h8000,4);put('h8001,0);
   paused=1;load=1;
   for(int w=0;w<3;w++)begin state_addr=32+w;state_in=words[w];tick();end
   load=0;paused=0;latch[0]=0;latch[1]=1;
   check_pattern(0,'h1000);check_pattern('h1fff,'hfff);
   for(int v=0;v<64;v++)begin
     bank(6,v); cpu='h8123;#1;
     if(prg!==25'((v<<13)+'h123))$fatal(1,"PRG %0d got %h",v,prg);
     cpu='hfffc;#1;if(prg!==25'h7fffc)$fatal(1,"reset vector");
   end
   for(int mode=0;mode<2;mode++)begin
     put('ha000,mode);
     for(int n=0;n<4;n++)begin
       ppu='h2000+(n<<10);access_end=1;tick();access_end=0;
       if(!nt || nt_a10!==(mode ? ppu[11] : ppu[10]))$fatal(1,"nametable %h",ppu);
     end
   end
   put('ha001,128);cpu='h6000;#1;if(!cpu_allowed)$fatal(1,"SRAM read");
   put('ha001,192);cpu='h6000;cpu_write=1;#1;if(cpu_allowed)$fatal(1,"SRAM protected write");
   $display("PASS mapper165 pins %0d pattern checks, all 256 values, 64 PRG banks, saved latches",checks);
   $finish;
 end
endmodule
