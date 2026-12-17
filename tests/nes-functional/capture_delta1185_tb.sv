// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module capture_delta1185_tb;
 reg clk=0,reset=1,stop=0,start=0,base_valid=1,grant=0;
 always #5.952 clk=~clk;
 wire request,released,ready,full_required;wire [11:0] address;wire [7:0] count;
 reg [15:0] generation,ack_generation;reg final_ack=0,full_restore_commit=0;
 wire [12:0] history_address;wire history_write,history_committing;wire [7:0] history_write_data;
 integer commit_ticks,commit_file,prev_ack=0,prev_commit=0;
 reg [10:0] window_address;wire [7:0] window_data;
 reg [6:0] index;wire [19:0] change,expected;
 reg [7:0] page[0:4095], bank[0:8191], corpus[0:290815];
 integer trace=0,trgen,trstart,trshow,track,trline,trrelease,trlast,trpayload,trrecover,tre0,trreads;
 string tracepath;
 integer resident[0:1],g,cycles,reads,last,fd,delta,b,i,phase;
 reg [7:0] current_data,history_data;
 nes_capture_delta1185 dut(.*);
 always @(posedge clk)if(request && grant)begin
  current_data<=page[address];history_data<=bank[history_address];
 end
 always @(posedge clk)if(history_write)bank[history_address]<=history_write_data;
 task scan;
  @(negedge clk);start=1;@(negedge clk);start=0;reads=0;cycles=0;last=0;
  while(!released)begin
   grant=(cycles%4!=phase); // exercise stalls on either alignment
   if(request && grant)begin
    reads++;last=cycles+1;
   end
   @(negedge clk);cycles++;
   if(cycles>15000)$fatal;
  end
  if(request || reads!=8192 || last+1!=cycles || !ready)$fatal(1,"lease");
 endtask
 task retire(input integer token);
  @(negedge clk);final_ack=1;ack_generation=token;full_restore_commit=(ready && full_required && token==generation);
  @(negedge clk);final_ack=0;full_restore_commit=0;commit_ticks=0;
  while(history_committing)begin
   grant=(commit_ticks%4!=phase);@(negedge clk);commit_ticks++;if(commit_ticks>180)$fatal;
  end
 endtask
 initial begin
  if($value$plusargs("RECEIPTS=%s",tracepath))begin trace=$fopen(tracepath,"r");if(!trace)$fatal;end
  $readmemh("pages.hex",corpus);
  if(!$value$plusargs("PHASE=%d",phase))phase=0;
  fd=$fopen("journal.txt","w");commit_file=$fopen("commit.txt","w");@(negedge clk);reset=0;
  for(g=905;g<=906;g++)begin
   b=g%2;for(i=0;i<4096;i++)bank[b*4096+i]=corpus[(g-905)*4096+i];
   resident[b]=g;
   final_ack=1;full_restore_commit=1;ack_generation=g;@(negedge clk);final_ack=0;full_restore_commit=0;
  end
  for(g=907;g<=975;g++)begin
   generation=g;b=g%2;base_valid=resident[b]==g-2;
   for(i=0;i<4096;i++)page[i]=corpus[(g-905)*4096+i];
   scan();if(full_required)$fatal(1,"unexpected overflow");
   $fdisplay(fd,"%0d %0d %0d %0d",g,cycles,reads,count);
   for(i=0;i<4096;i++)page[i]='hx; // collector immediately reuses the capture buffer
   for(i=0;i<count;i++)begin
    index=i;window_address=i*2;#1;
    if(change!==expected || change[7:0]!==corpus[(g-905)*4096+change[19:8]])$fatal;
    $fdisplay(fd,"%05x %05x",change,expected);
    @(negedge clk);if(request)$fatal;
   end
   if(trace)begin
    if($fscanf(trace,"%d %d %d %d %d %d %d %d %d %d %d",trgen,trstart,trshow,track,trline,trrelease,trlast,trpayload,trrecover,tre0,trreads)!=11)$fatal;
    if(prev_ack && (trstart-prev_ack)*64'd84000000 < prev_commit*64'd21477272)$fatal(1,"overlap");
    if(trgen!=g || trshow>=tre0 || tre0>=track || trrecover || trreads!=count*7)$fatal(1,"receipt %d",g);
   end
   for(integer h=0;h<6;h++)begin
    window_address=1024+h;@(negedge clk);
    case(h)
     0:if(window_data!=1)$fatal;
     1:if(window_data!=count)$fatal;
     2:if(window_data!=g[7:0])$fatal;
     3:if(window_data!=g[15:8])$fatal;
     4:if(window_data!=((g-2)&255))$fatal;
     5:if(window_data!=((g-2)>>8))$fatal;
    endcase
   end
   retire(g-1);if(!ready)$fatal(1,"stale ACK released journal");
   start=1;@(negedge clk);start=0;if(request || !ready)$fatal(1,"overwrote frozen owner");
   for(i=0;i<count;i++)begin
    for(integer j=0;j<7;j++)begin
     case(j)
      0:window_address=i*2;1:window_address=i*2+1;2:window_address=256+i*2;
      3:window_address=257+i*2;4:window_address=512+i*2;5,6:window_address=768+i*2;
     endcase
     @(negedge clk);
     case(j)
      0,2:if(window_data!==change[15:8])$fatal;
      1,3:if(window_data!=={4'b0,change[19:16]})$fatal;
      4,5,6:if(window_data!==change[7:0])$fatal;
     endcase
    end
   end
   retire(g);if(ready)$fatal;
   $fdisplay(commit_file,"%0d %0d",g,commit_ticks);
   prev_ack=track;prev_commit=commit_ticks;
   resident[b]=g;
   for(i=0;i<4096;i++)if(bank[b*4096+i]!==corpus[(g-905)*4096+i])$fatal;
  end
  $fclose(fd);$fclose(commit_file);
  for(integer n=127;n<=129;n++)begin
   generation=g-1;ack_generation=generation-2;full_restore_commit=1;final_ack=1;
   @(negedge clk);full_restore_commit=0;final_ack=0;
   for(i=0;i<4096;i++)page[i]=bank[b*4096+i]^(i<n);
   scan();
   if(full_required!==(n>128) || count!=(n>128?128:n))$fatal(1,"capacity %d",n);
   retire(generation);
  end
  for(i=0;i<4096;i++)page[i]=~bank[b*4096+i];
  scan();if(!full_required)$fatal(1,"overflow accepted");
  retire(generation);base_valid=0;for(i=0;i<4096;i++)page[i]=bank[b*4096+i];
  scan();if(!full_required)$fatal(1,"unknown base accepted");
  retire(generation);start=1;@(negedge clk);start=0;repeat(400)@(negedge clk);stop=1;@(negedge clk);
  if(request || ready || released || !full_required)$fatal(1,"partial STOP");stop=0;
  // Cancel a partially committed history write. Neither bank may be reused.
  base_valid=1;ack_generation=generation-2;final_ack=1;full_restore_commit=1;
  @(negedge clk);final_ack=0;full_restore_commit=0;
  for(i=0;i<4096;i++)page[i]=bank[b*4096+i]^(i<12);
  scan();if(full_required)$fatal;final_ack=1;ack_generation=generation;
  @(negedge clk);final_ack=0;grant=1;repeat(3)@(negedge clk);stop=1;#1;
  if(history_write)$fatal;@(negedge clk);stop=0;scan();if(!full_required)$fatal;
  $display("PASS1185 69 generations, two passes, release, overflow, missing base, STOP");$finish;
 end
endmodule
