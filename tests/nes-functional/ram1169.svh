// SPDX-License-Identifier: MIT
// Route the SPI client through the collector's single existing address bus.
wire [10:0] read_index;
reg cs=0, sample=0, send_bit=0, cancel=0;
wire send_data, poison;
wire [5:0] retired;
assign query_index=cs?{2'd0,read_index}:export_index;
nes_row_spi1169 port(
 .clk(clk),.reset(reset),.start(frame.start),.stop(cancel|release_frame),
 .fault(rom_fault|invalid),.selected(cs),.rise(sample),.mosi(send_bit),
 .generation(generation),.commit(frame.row_commit),
 .changed(frame.compact.changed && !frame.row_patched),
 .copied(frame.compact.copy_busy && frame.compact.copy_column==32),
 .obj_write(frame.compact.accept && frame.compact.obj),.obj_slot(index_now),
 .y(frame.committed_row),.count(object_count),.groups(group_count),
 .map_q(frame.compact.map_q),.raster_v(frame.raster.row_q[14:0]),
 .object_q(frame.compact.object_q),.address(read_index),.miso(send_data),
 .invalid(poison),.retired(retired));
integer epoch, schedule_fd, rx_fd, rel, bytes, actual_peak=0, outstanding;
always @(posedge clk)if(cs && (query || release_frame))$fatal(1,"port conflict");
always @(negedge clk)if(f==last && port.live)begin
 outstanding=70*(port.ready-port.issued);
 if(port.front && port.obj==0)outstanding+=port.front*8+4;
 if(port.tail && port.obj<2)outstanding+=(port.tail-port.front)*8+4;
 if(outstanding>actual_peak)actual_peak=outstanding;
end

// SPI mode 0. First sample half a bit from CS. Model each edge from the
// absolute host bit index so that rounding does not accumulate.
function automatic integer delay_ticks(input longint halves);
 delay_ticks=(halves*21477272+5249999)/5250000;
endfunction
task automatic packet(input integer id,len,input bit stale,abort_mid);
 integer begin_tick,j;
 reg [23:0] cmd;
 reg [7:0] rx;
 begin
  cmd={id[7:0],generation^{15'd0,stale}};
  begin_tick=ticks;cs=1;
  for(j=0;j<len*8;j++)begin
   send_bit=j<24?cmd[23-j]:0;
   while(ticks<begin_tick+delay_ticks(2*j+1)-1)@(negedge clk);
   sample=1;
   @(posedge clk);
   rx={rx[6:0],send_data};
   @(negedge clk);sample=0;
   if(abort_mid && j==51)begin
    cancel=1;@(negedge clk);cancel=0;
    if(port.live || send_data || retired!=0)$fatal(1,"stale SPI after STOP");
   end
   if(j%8==7)begin
    if(!abort_mid && len==4 && rx!==0)$fatal(1,"invalid header response");
    if(!abort_mid && len>4)$fwrite(rx_fd,"%02h",rx);
   end
  end
  while(ticks<begin_tick+delay_ticks(len*16))@(negedge clk);
  cs=0;@(negedge clk);
 end
endtask
initial begin
 schedule_fd=$fopen("requests.txt","r");rx_fd=$fopen("responses.txt","w");
 wait(f==first && frame.row_commit && frame.committed_row==1);
 repeat(80)@(negedge clk);
 packet(0,8,0,1);
 wait(f==last && frame.row_commit && frame.committed_row==0);
 @(posedge clk);@(negedge clk);epoch=ticks;
 repeat(40)@(negedge clk);
 packet(1,4,0,0);packet(0,4,1,0);
 if(retired || poison)$fatal(1,"bad command advanced");
 for(integer k=0;k<26;k++)begin
  if($fscanf(schedule_fd,"%d %d",rel,bytes)!=2)$fatal(1,"schedule");
  while(ticks<epoch+rel)@(negedge clk);
  if(ticks!=epoch+rel || poison || !port.available)$fatal(1,"late request %d",k);
  $fwrite(rx_fd,"%0d %0d ",k,ticks-epoch);
  packet(k,bytes,0,0);
  $fwrite(rx_fd," %0d\n",ticks-epoch-1);
  if(retired!=k+1 || poison)$fatal(1,"retire %d",k);
 end
 $fclose(rx_fd);$fclose(schedule_fd);
 wait(owned && geometry_valid);
 if(poison || port.issued!=24 || port.obj!=2 || retired!=26)$fatal(1,"coverage");
 $display("PASS RAM1169 packets=26 peak=%0d stop=1 stale=1 order=1",actual_peak);
end
