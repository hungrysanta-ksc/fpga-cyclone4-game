// Drive the external pins using the same image as the in-game SAVE.
 initial begin
  int idx;
  $readmemh("game.hex", image);
  repeat(4)@(negedge clk);reset=0;
  paused=1;drained=1;packet(1,0,0);packet(3,0,0);
  if(saves!=1)$fatal(1,"capture refused");
  sleeping=1;
  for(int i=0;i<2658;i++)begin
   idx=(i+1)%2658;
   issue(0,idx,image[idx]);
   packet(0,0,0);
   if(rx[1][2]!==1 || rx[1][7]!==0 || {rx[2],rx[3]}!==idx[15:0])$fatal(1,"bad SAVE index");
   for(int k=0;k<8;k++)if(rx[4+k]!==image[idx][8*k+:8])$fatal(1,"bad SAVE lane");
   if(i==0)begin
    packet(5,idx+1,image[idx]);packet(5,idx,~image[idx]);
    if(acks)$fatal(1,"bad index/echo accepted");
   end
   packet(5,idx,image[idx]);
   if(acks!=i+1)$fatal(1,"SAVE ACK");
  end
  sleeping=0;packet(0,0,0);
  if(!rx[1][5] || rx[1][7])$fatal(1,"SAVE finish");
  packet(4,0,0);sleeping=1;issue(1,0,0);
  packet(6,0,image[0],8);packet(6,0,image[0],13,1);packet(6,1,image[1]);
  if(acks!=2658)$fatal(1,"short, bad CRC or wrong identity accepted");
  reset=1;repeat(4)@(negedge clk);
  if(hold_core || stream_done || selected || dut.pending)$fatal(1,"partial STOP");
  reset=0;sleeping=0;paused=0;packet(1,0,0);packet(4,0,0);
  if(loads!=1)$fatal(1,"restored before SAFE");
  paused=1;packet(4,0,0);sleeping=1;
  if(loads!=2)$fatal(1,"LOAD refused");
  for(int i=0;i<2658;i++)begin
   issue(1,i,0);packet(6,i,image[i]);
   if(acks!=2659+i || last_load!==image[i])$fatal(1,"LOAD %d",i);
  end
  @(negedge clk);restored=1;sleeping=0;@(negedge clk);restored=0;
  packet(0,0,0);if(!rx[1][5]||rx[1][7])$fatal(1,"LOAD finish");
  packet(2,0,0);if(hold_core)$fatal(1,"resume");
  $display("PASS cart SPI 2658 words each way, identity, CRC, echo, STOP, SAFE, resume");
  $finish;
 end
endmodule
