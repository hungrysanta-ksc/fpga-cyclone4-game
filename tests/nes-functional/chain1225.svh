// SPDX-License-Identifier: MIT
 reg [23:0] cart_addr=0;
 reg [7:0] cart_in=0;
 wire [7:0] cart_out;
 wire cart_hit;
 bit cart_rd=1,cart_wr=1;
 integer fd,frame_no,last_busy,check_at,first_at,show_at,ack_at,n_dma,at,n_bytes,used,prev_start;
 integer old_hits,old_paid,old_r,old_w,old_q,old_clashes,old_cpu,old_dmc;
 reg [7:0] have,more,size,a1,b1,a2,b2,v1,v2,v3;
 task automatic fetch(input [23:0] ad,output [7:0] val);
   cart_addr=ad;cart_rd=0;step();val=cart_out;
   if(!cart_hit || $isunknown(val))$fatal(1,"read %h %h",ad,val);
   cart_rd=1;step();
 endtask
 task automatic send(input [23:0] ad,input [7:0] val);
   cart_addr=ad;cart_in=val;cart_wr=0;step();cart_wr=1;step();
 endtask
 bit was_drained;
 always @(posedge clk)begin
   if(playing && console.core.cpu_ce && joypad_clock[0])
     $fdisplay(logfd,"C %d %d %b",scanline,cycle,pad[0]);
   if(live && frame.cart.journal.writing)
     $fdisplay(logfd,"H %d %d",tick,frame.cart.journal.actual);
   if(live && frame.cart.journal.drained && !was_drained)
     $fdisplay(logfd,"T %d",tick);
   was_drained<=frame.cart.journal.drained;
 end
 always @(negedge clk) if(live && ready && latest<0)latest=tick;
 task automatic run_chain;
   fd=$fopen(PHASE_PS?"bus6.txt":"bus24.txt","r");
   prev_start=-1;
   for(g=970;g<=975;g++)begin
     if($fscanf(fd,"%d %d %d %d %d %d %d",frame_no,last_busy,check_at,first_at,show_at,ack_at,n_dma)!=7 || frame_no!=g)
       $fatal(1,"schedule");
     gen=g-969;
     while(begin_frame!==1'b1)begin
       if(prev_start>=0 && cycles-prev_start>357368)$fatal(1,"skipped capture");
       step();
     end
     if(prev_start>=0 && cycles-prev_start!=357368 && cycles-prev_start!=357364)$fatal(1,"period");
     base=cycles;prev_start=cycles;live=1;count=0;latest=-1;end_t=-1;freed=-1;
     old_hits=hits;old_paid=paid;old_r=hreads;old_w=hwrites;old_q=pushed;
     old_clashes=clashes1211;old_cpu=game_prg;old_dmc=game_dmc;
     $fdisplay(logfd,"F %d %d",g,base);
     step();
     if(generation!==gen || ref_gen!==gen)$fatal(1,"generation");
     while(tick<305900)step();
     if(!owned || !valid || !warm_map || !frame.cart.journal.running)$fatal(1,"frame ownership");
     used=0;more=1;
     while(more)begin
       have=0;
       while(!have)begin
         fetch('h6069,have);
         if(tick>=check_at)$fatal(1,"map late");
       end
       fetch('h410408,size);fetch('h41040a,more);
       for(i=0;i<size;i++)begin
         fetch('h410000+2*i,a1);fetch('h410001+2*i,b1);
         fetch('h410100+2*i,a2);fetch('h410101+2*i,b2);
         fetch('h410200+2*i,v1);fetch('h410300+2*i,v2);fetch('h410300+2*i,v3);
         if({a1,b1,v1}!=={a2,b2,v2} || v2!==v3)$fatal(1,"independent");
         $fdisplay(logfd,"R %d %d",{b1,a1},v1);used++;
       end
       send('h606a,1);
     end
     if(last_busy>=0)begin
       if(tick>305881+last_busy)$fatal(1,"map overrun");
       while(tick<305881+last_busy)step();
       address=24'h00606e;rd=0;step();
       if(oe_n || data!==0 || ready)$fatal(1,"expected busy");
       rd=1;step();
     end
     if(tick>check_at)$fatal(1,"map overrun");
     while(tick<check_at)step();
     address=24'h00606e;rd=0;step();
     if(oe_n || data!==ready)$fatal(1,"inconsistent poll");
     if(!ready)$fatal(1,"missed retry %d %d",g,tick);
     rd=1;step();
     len=dut.cursor;i=0;
     repeat(n_dma)begin
       if($fscanf(fd,"%d %d",at,n_bytes)!=2 || tick>at)$fatal(1,"burst");
       while(tick<at)step();
       if(!ready)$fatal(1,"late DMA");
       repeat(n_bytes)begin
         address=24'h42a000+i;rd=0;repeat(3)step();
         if(oe_n || $isunknown(data))$fatal(1,"read tile");
         $fdisplay(logfd,"D %h",data);
         rd=1;step();i++;
         if(covered!==(i==len))$fatal(1,"coverage");
         repeat(4)step();
       end
     end
     if(tick>show_at || !covered || i!=len || freed<end_t || end_t!=begin_t+305881 ||
        freed-end_t>35102 || !warm_map || popped!=pushed || qreads!=qwrites || qmem_fault)
       $fatal(1,"incomplete %d %d %d %d %d %d",g,i,len,freed,end_t,tick);
     while(tick<show_at)step();
     send('h6070,gen[7:0]);send('h6071,gen[15:8]);send('h6072,g[0]);send('h6073,0);
     while(tick<ack_at)step();
     send('h6062,1);
     live=0;
     if(!frame.cart.journal.check_map.usable[g[0]] || frame.cart.journal.running)$fatal(1,"retirement");
     repeat(3)step();
     permit=1;#1;
     // A CPU/DMC read may still own the ROM at the display receipt.
     // Leave permission asserted until the arbiter is empty.
     while(!retire && tick<ack_at+1024)begin
       if(retire!==0 || drained!==0)$fatal(1,"inconsistent drain");
       step();
     end
     if(!retire || !drained)$fatal(1,"no retirement");
     $display("COMMIT1225 %d %d",g,tick-ack_at);
     step();permit=0;step();
     $display("CHAIN1225 %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d",g,base,freed-end_t,latest,check_at,first_at,ack_at,used,len,hits-old_hits,paid-old_paid,hreads-old_r,hwrites-old_w,pushed-old_q,clashes1211-old_clashes,game_prg-old_cpu,game_dmc-old_dmc);
     $fflush(logfd);
   end
   $fclose(logfd);
   $display("PASS1223 game CHAIN1225");$finish;
 endtask
