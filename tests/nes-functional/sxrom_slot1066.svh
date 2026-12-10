reg ss=1,sck=0,mosi=0;
wire selected,miso,boot_hold;
bit checking=0;
wire bus_reply=selected?miso:1'b1;
nes_checkpoint_spi #(.BOOT_HOLD(1)) port(.clk(clk),.reset(core_reset),.ss(ss),.sck(sck),.mosi(mosi),
 .selected(selected),.miso(miso),.boot_hold(boot_hold),.hold_core(pause_req),.save(save_req),.load(load_req),
 .paused(paused),.sleeping(sleeping),.restored(restored),.drained(1'b1),
 .stream_write(put),.stream_read(get),.stream_addr(ptr),.stream_rnw(rnw),.stream_ena(request),.stream_be(be),.stream_done(ack),
 .bat_valid(1'b0),.bat_q(8'h00));
@PACKET@
integer words=0,init_clocks=0;
always @(posedge clk)if(!reset && !init_done)init_clocks++;
initial begin
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 $readmemh("user.hex",checkpoint);
 repeat(8)@(negedge clk);reset=0;
 // The 1065 linked ARM sent PAUSE after 2ms. Count cycles at the board's 22MHz.
 repeat(44000)@(negedge clk);
 packet(1,0,0);
 if(init_done || rx[1]!==8'hff || !boot_hold)$fatal(1,"early PAUSE unexpected reply or effect");
 do packet(0,0,0);while(rx[1]!==3);
 $display("READY after %0d clocks; old PAUSE missed",init_clocks);
 checking=1; packet(1,0,0);
 do packet(0,0,0);while(rx[1]!==3);
 packet(4,0,0);
 for(int i=0;i<WORDS;i++)begin
   do packet(0,0,0);while(rx[1]!==31);
   if({rx[2],rx[3]}!==16'(i))$fatal(1,"request %0d",i);
   packet(6,i,checkpoint[i]);words++;
   if((words%1024)==0)$display("restored %0d words",words);
 end
 // READING describes the last pending word and remains latched after restore.
 do packet(0,0,0);while((rx[1]&8'hb7)!==8'h23);
 if(core.core.multi_mapper.mapper_state!==checkpoint[33][25:0])$fatal(1,"mapper");
 for(int i=0;i<32768;i++)if(sx_memory[i]!==checkpoint[1634+i/8][8*(i%8)+:8])$fatal(1,"SRAM %0d",i);
 packet(2,0,0);wait(!paused);check_resumed_cpu(0);
 $display("PASS physical slot %0d SPI words, 32768 battery bytes and 64 CPU reads",words);$finish;
end
initial begin repeat(22000000)@(posedge clk);$fatal(1,"timeout at word %0d flags=%h",words,rx[1]);end
