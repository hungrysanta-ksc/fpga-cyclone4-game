 // GATED
 reg ss=1,sck=0,mosi=0;
 wire selected,bus_reply;
 nes_checkpoint_spi #(.BOOT_HOLD(1)) state_port(.clk(clk),.reset(core_reset),.ss(ss),.sck(sck),.mosi(mosi),
 .selected(selected),.miso(bus_reply),.paused(paused),.sleeping(sleeping),.restored(restored),
 .drained(rom_idle),.boot_hold(boot_hold),.hold_core(pause_req),.save(save_req),.load(load_req),
 .stream_ena(request),.stream_rnw(rnw),.stream_addr(ptr),.stream_write(put),.stream_be(be),
 .stream_done(ack),.stream_read(get),.bat_valid(1'b0),.bat_q(8'b0));
 // PACKET
 int acks=0;
 always @(posedge clk) if(!core_reset)begin
   if(ack)begin
     if(ptr!==BASE+2*acks || get!==checkpoint[acks])$fatal(1,"wrong restored word %0d",acks);
     acks++;
   end
   if(sleeping && core_req)begin
     $display("READ after=%0d addr=%h idle=%b time=%t",acks,core_key,rom_idle,$time);$fflush();
   end
   if(sleeping && request && !rom_idle)begin
     $display("COLLISION idx=%d ca=%h idle=%b time=%t",(ptr-BASE)>>1,ca,rom_idle,$time);$fflush();
     if(GATED)$fatal(1,"ROM gate failed");
   end
 end
 initial begin
  int polls=0;
  core.core.ppu.spriteeval.eval_count=0;
  fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
  fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
  $readmemh("slot.hex",checkpoint);
  repeat(8)@(negedge clk);reset=0;
  repeat(44000)@(negedge clk);
  packet(0,0,0);
  if(rx[1]!==3)$fatal(1,"BOOT %h",rx[1]);
  packet(1,0,0);
  do begin packet(0,0,0);polls++; if(polls>1024)$fatal(1,"PAUSE status %h",rx[1]);end while(rx[1]!==3);
  $display("PAUSED %d polls at %t",polls,$time);$fflush();
  packet(1,0,0);packet(0,0,0);
  if(rx[1]!==3)$fatal(1,"preload PAUSE %h",rx[1]);
  packet(4,0,0);
  polls=0;
  for(int i=0;i<WORDS;i++)begin
    do begin
      packet(0,0,0);polls++;
      if(!GATED && rx[1][7])begin
        $display("REPRO failed index %d after %d words, flags=%h",i,acks,rx[1]);$fflush();$finish;
      end
      if(rx[1][7] || polls>i+30)$fatal(1,"STATUS failure %d flags=%h",i,rx[1]);
    end while((rx[1]&8'h1e)!=8'h1e);
    if({rx[2],rx[3]}!==i[15:0])$fatal(1,"index %d vs %h%h",i,rx[2],rx[3]);
    packet(6,i,checkpoint[i]);
    if(acks!=i+1)$fatal(1,"word %d failed",i);
    if(i<5 || i==2145 || i%128==0)begin
      $display("WORD %d ACK %d polls %d time %t",i,acks,polls,$time);$fflush();
    end
    if(!GATED && i==65)begin $display("OLD no fault in registers");$finish;end
  end
  packet(0,0,0);
  if(rx[1]!==8'h2b)$fatal(1,"finish %h",rx[1]);
  packet(2,0,0);
  packet(0,0,0);
  if(pause_req || (rx[1]&8'h97))$fatal(1,"RESUME status %h",rx[1]);
  $display("PASS MXR 2146 words via 2.625MHz SPI real CPU, ROM arbiter, loader, %d polls, RESUME %h",polls,rx[1]);$fflush();
  wait(ce && line_no==8 && dot==2);
  for(int y=8;y<232;y++)for(int x=2;x<258;x++)begin
    if(x!=2 || y!=8)do @(posedge clk);while(!(ce && line_no==y && dot==x));
    if(service_fault || arb_fault || $isunknown(color))$fatal(1,"pixel or reader failure");
  end
  $display("PASS post-resume PPU 57344 defined pixels, no ROM fault");$finish;
 end
 initial begin repeat(7000000)@(posedge clk);$fatal(1,"timeout");end
endmodule
