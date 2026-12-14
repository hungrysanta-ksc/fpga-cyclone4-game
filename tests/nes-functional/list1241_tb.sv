// SPDX-License-Identifier: MIT
// Replay the producer interface, not the full board. Time-stamped live
// bus competition is tested separately in test_nes_list1241.py.
module list1241_tb;
 bit clk,reset,stop,take,fault,needed,map_put,obj_put,line,seal,retired;
 bit staged_source,cold,finished;
 reg [7:0] plans,count,y;
 reg [15:0] value,ref_gen;
 reg [31:0] oam,descriptor;
 reg [6:0] oam_index;
 reg [5:0] col;
 reg [2:0] line_fine;
 reg [23:0] address;
 wire [31:0] aux;
 wire blocked,collision;
 wire ref_live=!stop&&!reset&&!fault;
 `include "nes_list1241.svh"
 nes_side1210 side(.reset(reset||stop||take),.issue(needed),.plan_index(plans[6:0]),
    .read_index(list_hit ? {3'd0,list_index}:address[9:2]),.data(aux),.*);
 task automatic step;
    #2;if(!reset && !stop && !take && collision)$fatal(1,"port collision");
    clk=1;#2;clk=0;#1;
 endtask
 task automatic scroll(input [8:0] v);
    {col,line_fine}=v;line=1;step();line=0;
 endtask
 task automatic expect_at(input [23:0] a,input [7:0] v);
    address=a;step();
    if(!list_hit || list_byte!==v)$fatal(1,"read %h expected %h got %h",a,v,list_byte);
 endtask
 integer fd,g,i,j,n,k,first_x,next_x,a,b,exp,checks_done;
 reg [7:0] saved;
 integer active_words=0,hidden_words=0,stale_words=0;
 initial begin
    fd=$fopen("slots.txt","r");reset=1;step();reset=0;checks_done=0;
    for(g=906;g<=975;g++)begin
      if($fscanf(fd,"%d %d %d %d %d %d",j,count,first_x,next_x,n,k)!=6||g!=j)$fatal(1,"generation");
      ref_gen=g-904;take=1;plans=0;staged_source=0;finished=0;step();take=0;
      y=0;scroll(first_x);y=1;scroll(next_x);
      for(i=0;i<n;i++)begin
        if($fscanf(fd,"%d %d %d %h %h",needed,obj_put,oam_index,descriptor,b)!=5)$fatal(1,"descriptor");
        map_put=!obj_put;value=b;oam=b;
        step();plans=plans+needed;needed=0;obj_put=0;map_put=0;step();
      end
      seal=1;step();seal=0;staged_source=1;
      expect_at('h428000,'hff);
      finished=1;staged_source=0;expect_at('h428000,'hff);
      staged_source=1;
      for(i=0;i<k;i++)begin
        if($fscanf(fd,"%d %d",a,exp)!=2)$fatal(1,"bus");
        expect_at(a,exp);checks_done++;
      end
      // Read the real object storage after the list. Count the words that
      // must be hidden by a future DMA adapter, without masking them here.
      if(g!=906)begin
        if(count!=now_objects || count!=issued_objects)$fatal(1,"OAM count");
        for(i=0;i<count || i<old_objects;i++)begin
          if($fscanf(fd,"%h",exp)!=1)$fatal(1,"OAM stimulus");
          address=24'h410a00+4*i;step();
          if(i<count)begin
            if(aux!==exp)$fatal(1,"OAM %d %d",g,i);
            active_words++;
          end else begin
            if(exp!==32'h0000f000)$fatal(1,"hidden object value");
            if(aux!==exp)stale_words++;
            hidden_words++;
          end
        end
      end
      if(g==970)begin
        // Change a primary RAM word without changing the checker.
        address=24'h42800c;step();saved=list_byte;
        side.storage[0][21]=~side.storage[0][21];
        expect_at('h42800c,saved^8'h10);
        expect_at('h42808c,saved);
        side.storage[0][21]=~side.storage[0][21];
        // Exercise the checker port separately, including scroll
        // and an address beyond the plan.
        checks[0][0]=~checks[0][0];
        expect_at('h42800c,saved);
        expect_at('h42808c,saved^8'h10);
        checks[0][0]=~checks[0][0];
        expect_at('h42800c+2*plans,'hff);
        scroll(next_x^1);
        expect_at('h428004,first_x);
        expect_at('h428084,next_x^1);
        cold=1;expect_at('h428000,'hff);cold=0;
        fault=1;expect_at('h428000,'hff);fault=0;
        plans=32;expect_at('h428000,'hff);
      end
      retired=1;step();retired=0;
    end
    // A stopped request may not advance count history. Even when
    // the bus still drives an old address, no word can be consumed.
    take=1;finished=0;staged_source=0;step();take=0;
    needed=1;obj_put=1;step();obj_put=0;needed=0;
    if(!blocked)$fatal(1,"expected pending object");
    stop=1;expect_at('h428000,'hff);
    if(old_objects!==0 || blocked)$fatal(1,"stale history");
    $display("OAM1241 active=%0d hidden=%0d stale=%0d",active_words,hidden_words,stale_words);
    $display("PASS1241 screens=69 reads=%0d",checks_done);$finish;
 end
endmodule
