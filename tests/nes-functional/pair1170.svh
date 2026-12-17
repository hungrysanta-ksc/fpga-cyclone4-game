// SPDX-License-Identifier: MIT
// Consecutive capture clocks. Reuse the real SPI BFM from ram1169.
// Release dates and non-input SPI reservations come from the coupled trace.
integer origin1170,seal1170,active1170=0,ended1170=0;
integer returned1170[0:1],ack1170[0:1],show1170[0:1],checked1170[0:1];
integer n1170,fd1170,op1170,at1170,end1170,seq1170,sz1170,which1170;
wire [7:0] index_now=frame.compact.same_object ?
 {1'b0,frame.compact.rank_slot[frame.compact.rank]} : object_count;
wire invalid=(errors!=0);
initial begin
 first=956;last=957;
 fd1170=$fopen("pair.txt","r");
 for(integer i=0;i<2;i++)
  if($fscanf(fd1170,"%d %d %d %d",returned1170[i],show1170[i],ack1170[i],checked1170[i])!=4)
   $fatal(1,"schedule header");
 repeat(4)@(negedge clk);reset=0;
 wait(initialized);@(negedge clk);origin1170=ticks;
 for(f=956;f<=957;f++)begin
  while(ticks<origin1170+(f-956)*357368)@(negedge clk);
  if(!initialized || owned || ticks!=origin1170+(f-956)*357368)$fatal(1,"missed capture");
  name=$sformatf("frame%0d.hex",f);$readmemh(name,stimulus);
  name=$sformatf("frame%0d.palette",f);$readmemh(name,palfile);palette=palfile[0];
  for(t=7*341+257;t<=232*341+1;t++)begin
   @(negedge clk);scanline=t/341;dot=t%341;drive=stimulus[t];ppu_ce=1;
   @(negedge clk);ppu_ce=0;repeat(2)@(negedge clk);
  end
  wait(!owned && !active);
 end
 wait(ended1170);
 $display("PASS PAIR1170 two captures, 52 reads");
 $finish;
end
initial begin
 for(integer i=0;i<2;i++)begin
  wait(frame.row_commit && frame.committed_row==0);
  @(posedge clk);@(negedge clk);
  if(i==0)begin seal1170=ticks+304511;active1170=1;end
  if(ticks!=seal1170+i*357368-304511 || generation!=i+1)$fatal(1,"generation slip");
  wait(owned);
  @(posedge clk);@(negedge clk);
  if(!geometry_valid || poison || retired!=26 || ticks!=seal1170+i*357368)$fatal(1,"seal slip");
  if(returned1170[i]>35102 || show1170[i]>=ack1170[i] || ack1170[i]>=checked1170[i])
   $fatal(1,"return/ACK order");
  repeat(returned1170[i]-1)@(negedge clk);manual_release=1;
  @(negedge clk);manual_release=0;
  if(owned || port.live)$fatal(1,"ownership retained");
  $display("RETURN frame=%0d clock=%0d",956+i,ticks-seal1170);
 end
end
initial begin
 wait(active1170);
 rx_fd=$fopen("joined.txt","w");
 for(integer i=0;i<2;i++)begin
  if($fscanf(fd1170,"%d",n1170)!=1)$fatal(1,"missing transfer count");
  seq1170=0;
  for(integer z=0;z<n1170;z++)begin
   if($fscanf(fd1170,"%d %d %d %d",op1170,at1170,end1170,sz1170)!=4)$fatal(1,"schedule entry");
   while(ticks<seal1170+at1170)@(negedge clk);
   if(ticks!=seal1170+at1170 || end1170<=at1170)$fatal(1,"SPI overlap");
   if(op1170==1)begin
    if(i && at1170<checked1170[0])$fatal(1,"read before checked ACK");
    if(!port.available || poison || generation!=i+1)$fatal(1,"not ready");
    packet(seq1170,sz1170,0,0);
    if(ticks!=seal1170+end1170+1 || retired!=seq1170+1)$fatal(1,"SPI length");
    $fwrite(rx_fd,"\n");seq1170++;
   end else begin
    repeat(end1170-at1170)@(negedge clk);
    if(cs)$fatal(1,"SPI conflict");
   end
  end
  if(seq1170!=26)$fatal(1,"lost packet");
 end
 $fclose(rx_fd);$fclose(fd1170);ended1170=1;
end
