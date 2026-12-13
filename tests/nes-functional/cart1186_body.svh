 reg [7:0] pages[0:71*4096-1];
 integer reads=0,first_tick,done_tick,edges=0;always @(posedge clk)begin
   edges<=edges+1;
   if(dut.delta.released)done_tick<=edges;
 end
 task chunk(input integer g,k,input bit corrupt);
   reg [15:0] crc;
   for(int i=0;i<147;i++)tx[i]=0;
   tx[0]='he1;tx[1]='h3a;tx[9]=g;tx[10]=g>>8;tx[11]=k;tx[13]=128;
   for(int i=0;i<128;i++)tx[17+i]=pages[(g-905)*4096+k*128+i];
   crc='hffff;for(int i=0;i<145;i++)crc=c16(crc,tx[i]);
   tx[145]=crc>>8;tx[146]=crc^corrupt;transfer(147);
 endtask
 task check_byte(input integer a,v);
   address=a;rn=0;#150;
   if(oe!==0 || dir!==1 || dout!==v[7:0])$fatal(1,"window %x expected %x got %x",a,v,dout);
   rn=1;#24;reads++;
 endtask
 task final_receipt(input integer gen);
   reg [15:0] crc;prepare(gen,3);tx[9]=gen;tx[10]=gen>>8;ack[8]=tx[9];ack[9]=tx[10];
   crc='hffff;for(int i=0;i<17;i++)crc=c16(crc,tx[i]);tx[17]=crc>>8;tx[18]=crc;
   transfer(19);publish();if(fault)$fatal(1,"final ACK");
 endtask
 task frame(input integer g,input bit cold);
   integer changes;
   first_tick=edges;
   for(int k=0;k<32;k++)chunk(g,k,0);
   wait(dut.delta.released);@(posedge clk);#20;
   check_byte('h410400,cold?2:1);check_byte('h410402,g);check_byte('h410403,g>>8);
   changes=0;
   if(!cold)begin
     for(int k=0;k<4096;k++)if(pages[(g-905)*4096+k]!=pages[(g-907)*4096+k])begin
       for(int plane=0;plane<2;plane++)begin
         check_byte('h410000+256*plane+changes*2,k);
         check_byte('h410001+256*plane+changes*2,k>>8);
         check_byte('h410200+256*plane+changes*2,pages[(g-905)*4096+k]);
       end
       changes++;
     end
     check_byte('h410401,changes);
   end
   if(cold)for(int k=0;k<4096;k++)write_byte('h412000+k,pages[(g-905)*4096+k]);
   if(cold)check_byte('h410406,1);
   $display("FRAME1186 %0d %0d %0d %0d",g,cold,changes,done_tick-first_tick);
   final_receipt(g);wait(dut.delta.state==0);#30;
   for(int k=0;k<4096;k++)
     if(dut.delta.histories[(g%2)*4096+k]!==pages[(g-905)*4096+k])$fatal(1,"history %d %d",g,k);
 endtask
 initial begin
   $readmemh("pages.hex",pages);#(PHASE);restart();
   frame(905,1);frame(906,1);frame(907,0);
   chunk(908,0,0);stop=1;#200;
   address='h410400;rn=0;#60;if(!oe||dir)$fatal(1,"stopped OE");rn=1;stop=0;#100;
   frame(908,1);frame(909,1);frame(910,0);
   chunk(911,0,1);if(!fault || dut.delta.page_complete)$fatal(1,"bad CRC accepted");
   $display("PASS1186 SPI window cold STOP history reads %d",reads);$finish;
 end
 initial begin #200000000;$fatal(1,"timeout state=%d chunk=%d fault=%d",dut.delta.state,dut.delta.chunk,fault);end
endmodule
