// SPDX-License-Identifier: MIT
// The core never resets. A cancellation restarts only the transport.
reg [7:0] pages[0:16383];
reg [23:0] loc=0;
bit reading=0,commit50=0,proof50=0,rebuild=1;
wire take50,joined,seeded,invalid,lease_error,waiting50,export_ok,prior_valid,pending50,allowed50;
integer page50=0,pos50=0,started50=0,owned50=0,freed50=0,sampled50=0,taken50=0;
wire [7:0] proof_value=pages[page50*4096+pos50];
wire [15:0] owner50=1+(page50%2);
always @(posedge clk)begin
 if(playing && !stop)begin
   if(invalid || lease_error)$fatal(1,"lease/proof %d %b %b",page50,invalid,lease_error);
   if(begin_frame)begin
     if(waiting50 || seeded || started50!=page50)$fatal(1,"overwrite %d %d",started50,page50);
     started50++;owned50=0;freed50=0;sampled50=0;
     $display("BEGIN1250 %d %d %d",page50,cycles,generation);
   end
   if(owned && !owned50)begin
     owned50=cycles;
     if(generation!==owner50 || !valid)$fatal(1,"invalid geometry %d %h",generation,errors);
   end
   if(owned50 && capture50.frame.source_free && !sampled50)sampled50=cycles;
   if(owned50 && release_source && !freed50)begin
     freed50=cycles;
     $display("FREE1250 %d %d %d %d %d",page50,cycles-owned50,sampled50-owned50,pushed,popped);
     if(!sampled50 || cycles-owned50>35102)$fatal(1,"late release");
   end
   if(proof50 && take50)begin
     if(hrdata!==proof_value)$display("DIFF1250 %d %h %h %h",page50,pos50,hrdata,proof_value);
     taken50++;
   end
 end
end
always @(posedge dst_clk)if(host_valid)$fdisplay(logfd,"INPUT %0d %h",page50,host_data);
task automatic cpu_read50(input [23:0] a);
 loc=a;reading=1;repeat(3)step();reading=0;repeat(3)step();
endtask
task automatic epoch50;
 for(page50=0;page50<4;page50++)begin
   while(!begin_frame)step();
   base=cycles;gen=owner50;
   step();
   while(!waiting50 || !freed50 || !capture50.frame.cart.journal.publish)begin
     if(tick>355000)$fatal(1,"publish timeout %b %b %b %b %b",waiting50,owned,freed50,capture50.frame.cart.busy,capture50.frame.cart.journal.publish);
     step();
   end
   while(popped!=pushed || exporter.state!=0)step();
   for(pos50=0;pos50<4096;pos50++)begin
     proof50=1;
     do step();while(!take50);
     step();proof50=0;step();
   end
   repeat(4)step();
   if(!allowed50 || !waiting50 || !capture50.frame.cart.journal.resume.checked_bank)$fatal(1,"invalid bank %d",page50);
   commit50=1;step();commit50=0;repeat(6)step();
   if(waiting50 || seeded!==page50[0])$fatal(1,"receipt %d",page50);
   $display("FULL1250 %d %d %d %d",page50,generation,tick,taken50);
   if(page50[0])begin
     cpu_read50('h41040d);
     if(!capture50.frame.cart.armed || joined)$fatal(1,"arm");
     if(page50==1)begin
       stop=1;repeat(12)step();
       if(joined || seeded || generation || capture50.frame.cart.journal.check_map.usable)$fatal(1,"cancel");
       stop=0;repeat(8)step();
       cpu_read50('ha000);
       if(joined || seeded)$fatal(1,"old entry");
     end else begin
       cpu_read50('ha000);
       if(!joined)$fatal(1,"no entry");
       rebuild=0;
     end
   end
 end
 if(started50!=4 || taken50!=16384 || pushed!=popped || !game_prg || !game_dmc)$fatal(1,"coverage");
 $display("PASS1250 %d %d %d %d %d %d",pushed,popped,game_prg,game_dmc,hreads,hwrites);
 $display("PASS1223 game");
 $fclose(logfd);$finish;
endtask
