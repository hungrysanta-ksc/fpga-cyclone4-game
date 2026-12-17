// SPDX-License-Identifier: MIT
// Compare the physical memory at the very first finished beat. Build
// expectations directly from the interfaces, not the RAM's write mux.
 integer plans1210,objs1210,dual1210,wipes1210,first1210;
 reg verified1210=1,queued1210;
 reg [31:0] expect1210[0:255];
 always @(posedge clk)if(!reset)begin
   if(capture_begin)begin
     plans1210=0;objs1210=0;dual1210=0;wipes1210=0;first1210=-1;
     verified1210=0;queued1210=0;
   end else if(!verified1210)begin
     if(frame.cart.slots.state==7)wipes1210++;
     if(frame.cart.slots.copying && first1210<0)first1210=wipes1210;
     if(frame.cart.blocked!==queued1210 || frame.cart.collision)$fatal(1,"pending");
     queued1210=frame.cart.issue && frame.cart.obj_put;
     if(queued1210)dual1210++;
     if(frame.cart.issue)begin
       if(plans1210>=128)$fatal(1,"descriptor wrap");
       expect1210[plans1210]={2'b0,frame.cart.obj_put,frame.cart.slot,frame.cart.tag,frame.cart.mask};
       plans1210++;
     end
     if(frame.cart.obj_put)begin
       if(objs1210>=128 || frame.cart.oam_index!=objs1210)$fatal(1,"OAM wrap");
       expect1210[128+objs1210]=frame.cart.oam;
       objs1210++;
     end
     if(frame.cart.finished)begin
       if(frame.cart.blocked || queued1210 || frame.cart.plans!=plans1210 || wipes1210!=383)
         $fatal(1,"unfinished writes");
       for(integer k=0;k<256;k++)if(k<plans1210 || (k>=128 && k-128<objs1210))begin
         if(frame.cart.combined.side.storage[k]!==expect1210[k])$fatal(1,"side %d %d",f,k);
         `ifdef TRANSCRIPT
         if(!other.finished || other.combined.side.storage[k]!==expect1210[k])$fatal(1,"phase side");
         `endif
       end
       verified1210=1;
       $display("SIDE1210 %0d %0d %0d %0d %0d",f,plans1210,objs1210,dual1210,first1210);
     end
   end
 end
