// SPDX-License-Identifier: MIT
task automatic cycle;@(negedge clk);endtask
task automatic fetch(input [23:0] a,output [7:0] d);
 begin
   cart_addr=a;cart_rd=0;cycle();d=cart_out;
   if(!cart_hit || ^d===1'bx)$fatal(1,"undefined address %h %h",a,d);
   cart_rd=1;cycle();
 end
endtask
task automatic send(input [23:0] a,input [7:0] d);
 begin
   cart_addr=a;cart_wr=0;cart_in=d;cycle();cart_wr=1;cycle();
 end
endtask
task automatic receipt(input [15:0] g,input bit dest);
 begin
   send('h6070,g[7:0]);send('h6071,g[15:8]);send('h6072,dest);send('h6073,0);
   repeat(4)cycle();send('h6062,1);
 end
endtask
task automatic consume_all(input integer g);
 reg [7:0] ready,count,more,a,b,c,d,v,w,z;
 integer i,used;
 begin
   more=1;used=0;
   while(more)begin
     ready=0;
     while(!ready)fetch('h6069,ready);
     fetch('h410408,count);fetch('h41040a,more);
     for(i=0;i<count;i++)begin
       fetch('h410000+2*i,a);fetch('h410001+2*i,b);
       fetch('h410100+2*i,c);fetch('h410101+2*i,d);
       fetch('h410200+2*i,v);fetch('h410300+2*i,w);fetch('h410300+2*i,z);
       if({a,b,v}!=={c,d,w} || v!==z || v!==pages[(g-905)*4096+{b,a}])
         $fatal(1,"false record %d %d %h %h vs %h %h oracle %h",g,used,{b,a},v,{d,c},w,pages[(g-905)*4096+{b,a}]);
       used++;
     end
     send('h606a,1);
   end
   if(g<=906 && used!=4096)$fatal(1,"full recovery missing %d",used);
   receipt(g-904,g[0]);
 end
endtask
