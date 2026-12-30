 // Suffix for tests/nes-functional/ff3_spi_tb.sv including real VHDL walker.
 initial begin
  int polls=0;
  $readmemh("game.hex",image);
  repeat(9)@(negedge clk);reset=0;drained=1;
  // Stop while the sixth word is pending. A fresh boot may not see a
  // committed restore, stale file word or active RAM write.
  packet(0,0,0);packet(1,0,0);paused=1;packet(0,0,0);
  packet(4,0,0);
  for(int i=0;i<5;i++)begin
    packet(0,0,0);
    if(rx[1]!==8'h1f || {rx[2],rx[3]}!==i[15:0])$fatal(1,"partial index %d",i);
    packet(6,i,image[i]);
  end
  packet(0,0,0);
  if(rx[1]!==8'h1f || {rx[2],rx[3]}!==16'd5)$fatal(1,"missing sixth word");
  @(negedge clk);reset=1;paused=0;repeat(8)@(negedge clk);reset=0;
  packet(0,0,0);
  if(rx[1]!==3 || !boot_hold || link_restored || link_req || link_sleep || ram_write || reg_write)
    $fatal(1,"stale partial state");
  $display("PASS STOP during pending word 5, cold boot HELD SAFE, no stale writes");
  acks=0;link_commits=0;loads=0;
  packet(0,0,0);
  if(rx[1]!==3)$fatal(1,"BOOT status %h",rx[1]);
  packet(1,0,0);paused=1;
  packet(0,0,0);
  if(rx[1]!==3)$fatal(1,"PAUSE status %h",rx[1]);
  packet(1,0,0);packet(0,0,0);
  packet(4,0,0);
  if(loads!=1)$fatal(1,"RESTORE rejected");
  for(int i=0;i<2146;i++)begin
    if(i && i%32==0)#9017;
    do begin
      packet(0,0,0);polls++;
      if(rx[1][7] || polls>i+30)$fatal(1,"STATUS failure %d flags=%h",i,rx[1]);
    end while((rx[1]&8'h1e)!=8'h1e);
    if({rx[2],rx[3]}!==i[15:0])$fatal(1,"index %d vs %h%h",i,rx[2],rx[3]);
    packet(6,i,image[i]);
    if(acks!=i+1 || last_load!==image[i])$fatal(1,"word %d failed",i);
    if(i<2 || i==2145 || i%256==0)begin
      $display("WORD %d ACK %d polls %d time %t",i,acks,polls,$time);$fflush();
    end
  end
  packet(0,0,0);
  // Words 8..11 go to the palette by byte, bypassing the 64-bit bus.
  if(rx[1]!==8'h2b || ram_writes!==16648 || link_commits!=60)$fatal(1,"finish %h ram=%d regs=%d",rx[1],ram_writes,link_commits);
  packet(2,0,0);
  packet(0,0,0);
  if(hold_core || (rx[1]&8'h97))$fatal(1,"RESUME status %h",rx[1]);
  $display("PASS DDS 2146 words via 2.625MHz SPI, %d polls, %d RAM bytes, %d registers, RESUME %h",polls,ram_writes,link_commits,rx[1]);$finish;
 end
endmodule
