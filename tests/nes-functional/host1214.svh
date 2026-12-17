// SPDX-License-Identifier: MIT
// Replay the linked receiver between SPI transactions; clock each D0..D3
// on the DUT pins. 10 ns here scales one 21.477272 MHz source cycle.
 wire host_ready,s_spi,m_spi,ack_v,ack_r,ack_yes,receiver_fault;
 wire [15:0] ack_g,source_g;
 wire ack_in,source_yes;
 bit ss14=1,sck14,mosi14,host_done;
 nes_native_spi165 spi(qmem_fault,1'b0,1'b0,1'b0,dst_clk,reset,ss14,sck14,mosi14,s_spi,m_spi,
        host_valid,host_ready,host_data,ack_v,ack_r,ack_yes,ack_g,receiver_fault);
 nes_native_mailbox165 #(.WIDTH(17)) confirm(dst_clk,clk,reset,ack_v,ack_r,
        {ack_yes,ack_g},ack_in,1'b1,{source_yes,source_g});
 reg [7:0] reply14[0:258],tx14[0:258];
 integer jobs,bytes14=0,status14=0,blocks14=0;
 integer g14,j14,i14,n14,op14,gap14,ok14,rc14,start14,off14,wait14;
 reg [15:0] argument14,crc14;
 reg [7:0] byte14;
 function automatic [7:0] check8(input [7:0] a,b);
   reg [7:0] c;integer i;
   begin c=a^b;for(i=0;i<8;i++)c=c[7]?(c<<1)^7:c<<1;check8=c;end
 endfunction
 task automatic xfer14(input integer op,n,arg);
   integer j,b;
   reg [7:0] sum;
   begin
     for(j=0;j<n;j++)tx14[j]=0;
     tx14[0]=op;
     if(op!=209)begin
       tx14[2]=arg>>8;tx14[3]=arg;tx14[4]=op==211;tx14[5]=~tx14[4];
       sum=0;for(j=0;j<6;j++)sum=check8(sum,tx14[j]);
       tx14[6]=sum;tx14[7]=165;
     end
     ss14=0;#42.955;
     for(j=0;j<n;j++)for(b=7;b>=0;b--)begin
       mosi14=tx14[j][b];#41.236;sck14=1;
       reply14[j][b]=s_spi?m_spi:0;#41.236;sck14=0;
     end
     #42.955;ss14=1;#429.546;bytes14+=n;
     if(receiver_fault || qmem_fault)$fatal(1,"transport fault g=%d j=%d op=%h",g14,j14,op);
     if(op!=209)begin
       sum=0;for(j=1;j<=6;j++)sum=check8(sum,reply14[j]);
       if(reply14[1]!==8'hd6 || sum!==reply14[7])$fatal(1,"status CRC");
     end
   end
 endtask
 initial begin
   jobs=$fopen("host.txt","r");
   wait(!reset);
   while(!$feof(jobs))begin
     rc14=$fscanf(jobs,"%d %d %d %d %d %d %d\n",g14,j14,op14,n14,argument14,gap14,wait14);
     if(rc14!=7)$fatal(1,"host record %d",rc14);
     #(gap14*7.67045);
     start14=ticks;
     xfer14(op14,n14,argument14);
     if(op14==208 && wait14!=0)begin
       while(!reply14[2][0])begin
         status14++;
         #(wait14*7.67045);
         xfer14(208,8,0);
       end
       if({reply14[3],reply14[4]}!==blocks14[15:0])$fatal(1,"status token");
       off14={reply14[5][0],reply14[6]};
     end
     if(op14==209)begin
       if(off14!=n14-3)$fatal(1,"length %d %d %d %d",g14,j14,off14,n14-3);
       for(i14=1;i14<n14;i14++)begin
         rc14=$fscanf(jobs,"%h\n",byte14);
         if(rc14!=1 || reply14[i14]!==byte14)
           $fatal(1,"D1 g=%d j=%d byte=%d got %h want %h",g14,j14,i14,reply14[i14],byte14);
       end
     end
     if(op14==210)blocks14++;
     if(op14!=208)$display("ARM1214 %0d %0d %0d %0d %0d",g14,j14,op14,start14,ticks);
   end
   $display("PASS1214 ARM %0d %0d %0d",blocks14,bytes14,status14);
   host_done=1;
 end
