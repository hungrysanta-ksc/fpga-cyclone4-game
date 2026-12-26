// SPDX-License-Identifier: MIT
// A/B/C of the snapshot and lease on one physical write trace. Model
// geometry ownership at 232:1, allowing every unconflicted frame.
module burst1377;
 bit clk,reset,tap_ce,chr_changed,prime,commit_old,retire,hold_core;
 bit [8:0] scanline,cycle;
 bit [7:0] native_display_mask,live[0:4095],value;
 bit [11:0] addr;
 wire [8:0] dot=cycle;
 wire [2:0] start_vec,active_vec,lease_vec;
 integer stamp,frame,phase,scene;
 reg [39:0] writes[0:8191];
 integer started[0:2],dropped[0:2],restart[0:2],first_drop[0:2],last_drop[0:2];
 always @(posedge clk)if(chr_changed)live[addr]<=value;
 // Admission from the fitted source.
 ADMISSION
 for(genvar i=0;i<3;i++)begin: path
   bit active,owned;
   bit [15:0] gen;
   bit [7:0] q;
   wire [12:0] scan;
   wire [15:0] old_gen;
   wire snapshot_ready,conflict,lease,permit,fault,release_frame,drain_ok;
   wire fetch_owned=owned;
   integer scrub;
   wire initialized=scrub==0;
   wire ppu_ce=tap_ce && (i==2 ? GATE77 : GATE76);
   wire start=FRAME;
   wire take=prime || (BEGIN_EXPR);
   wire exported=commit_old || (owned && conflict && permit);
   wire discard=release_frame && conflict;
   assign start_vec[i]=take;
   assign active_vec[i]=active;
   assign lease_vec[i]=lease;
   always @(posedge clk)begin
     q<=live[scan[11:0]];
     if(reset)begin
       active<=0;owned<=0;gen<=0;scrub<=0;
       started[i]<=0;dropped[i]<=0;restart[i]<=-1;first_drop[i]<=-1;last_drop[i]<=-1;
     end else begin
       if(fault)$fatal(1,"lease %d",i);
       if(scrub>0)scrub<=scrub-1;
       if(take)begin
         gen<=gen+1;active<=1;
         if(!prime)begin
           started[i]<=started[i]+1;
           if(frame==3)restart[i]<=stamp;
           $display("ADMIT scene=%0d phase=%0d v=%0d gen=%0d frame=%0d clk=%0d",scene,phase,1375+i,gen+1,frame,stamp);
         end
       end
       if(conflict && last_drop[i]<0 && active && frame==0 && !release_frame && !lease && i==2)
         $fatal(1,"unreleased invalid collector");
       if(active && tap_ce && scanline==232 && cycle==1)begin
         active<=0;owned<=1;
       end
       if(release_frame)begin
         active<=0;owned<=0;scrub<=16384;
         if(discard)begin
           dropped[i]<=dropped[i]+1;
           if(first_drop[i]<0)first_drop[i]<=stamp;
           last_drop[i]<=stamp;
           $display("DROP scene=%0d phase=%0d v=%0d gen=%0d frame=%0d clk=%0d",scene,phase,1375+i,gen,frame,stamp);
         end
       end
       if(lease && discard)$fatal(1,"display lease lost");
       if(retire && !drain_ok)$fatal(1,"premature END");
     end
   end
   nes_capture_lease201 #(.EARLY_DROP(i==2)) ownership(
     .clk,.reset,.stop(1'b0),.capture_begin(take),.frame_owned(owned),.geometry_valid(!conflict),
     .frame_generation(gen),.export_release(exported),.export_error(conflict?4'd2:4'd0),
     .source_ready(1'b1),.source_is_rom(1'b1),.source_writing(1'b0),.live_epoch(32'd1),
     .reader_drained(1'b1),.retire_commit(retire),.retire_generation(old_gen),
     .release_frame,.lease_valid(lease),.retire_permitted(drain_ok),.export_permitted(permit),
     .captured_generation(old_gen),.fault,.invalid_active(active && conflict));
   `define SNAP_PORTS .clk,.reset,.start(take),.collecting(active),.discard,.retire,.changed(chr_changed),.start_gen(gen+16'd1),.live_gen(gen),.retire_gen(old_gen),.display_valid(lease),.display_gen(old_gen),.mx_192(1'b0),.cancel(1'b0),.read_req(1'b0),.read_gen(old_gen),.read_addr(18'd0),.scan_addr(scan),.scan_data(q),.can_start(snapshot_ready),.conflict
   if(i==0)begin: orig
     prior1375 #(.SHARE_CLEAN(1),.WIDTH(12)) shadow( `SNAP_PORTS );
   end else begin: now
     nes_mixed_snapshot1067 #(.SHARE_CLEAN(1),.WIDTH(12)) shadow( `SNAP_PORTS ,.store_addr({1'b0,addr}),.store_data(value));
   end
 end
 task tick;#1;clk=1;#1;clk=0;endtask
 integer index,linear_dot,first_store;
 initial begin
   $readmemh("SOURCE",writes);
   for(integer j=0;j<8192;j++)
     if($isunknown(writes[j]) || writes[j][19:8]!==j[11:0])$fatal(1,"bad store %d",j);
   for(scene=0;scene<2;scene++)for(phase=0;phase<2;phase++)begin
     reset=1;tap_ce=0;tick();reset=0;
     for(integer j=0;j<4096;j++)live[j]=8'hcc;
     repeat(4097)tick();
     if(phase)begin
       prime=1;tick();prime=0;tap_ce=1;scanline=232;cycle=1;tick();
       tap_ce=0;commit_old=1;tick();commit_old=0;repeat(16385)tick();
       if(lease_vec!=7)$fatal(1,"prior display");
     end
     index=scene*4096;first_store=writes[index][39:20]+phase;
     // Four NES clocks per dot. Keep the full scan and release timing.
     for(stamp=0;stamp<4*(3*89342+2650);stamp++)begin
       frame=(stamp/4+341)/89342;
       linear_dot=(stamp/4+341)%89342;
       scanline=linear_dot/341-1;cycle=linear_dot%341;
       tap_ce=(stamp%4)==0;
       native_display_mask=8'h1e;MASK_EDGES
       chr_changed=index<(scene+1)*4096 && stamp==writes[index][39:20]+phase;
       if(chr_changed)begin {addr,value}=writes[index][19:0];index++;end
       retire=phase && stamp==first_store+1000;
       tick();
     end
     tap_ce=0;
     if(index!=(scene+1)*4096 || active_vec!=7 || lease_vec!=0)$fatal(1,"restart");
     for(integer j=0;j<4096;j++)begin
       if(live[j]!==path[0].orig.shadow.shadow[j] || live[j]!==path[1].now.shadow.shadow[j] ||
          live[j]!==path[2].now.shadow.shadow[j])$fatal(1,"data %d",j);
     end
     for(integer j=0;j<3;j++)begin
       $display("SUMMARY scene=%0d phase=%0d v=%0d starts=%0d drops=%0d abort=%0d restart=%0d",scene,phase,1375+j,started[j],dropped[j],first_drop[j]-first_store,restart[j]);
       if(restart[j]!=4*(3*89342+7*341+257) || started[j]!=1+dropped[j])$fatal(1,"accounting");
     end
     // At 3046 in phase 0, a physical write coincides with 7:257.
     // Even 1376 must reject that edge. One clock later it can enter.
     if(dropped[0]!=1 || dropped[1]!=(scene==1 && !phase ? 2:3) || dropped[2]!=1 || first_drop[2]>=first_drop[0])$fatal(1,"burst admission");
   end
   // Blank alone, one isolated write, and enabled rendering must not
   // suppress the next eligible opportunity. Clear line history at dot 0.
   reset=1;tick();reset=0;tap_ce=1;cycle=0;native_display_mask=0;tick();
   cycle=1;chr_changed=1;tick();chr_changed=0;cycle=2;tick();
   if(uploading1377)$fatal(1,"single store");
   chr_changed=1;tick();chr_changed=0;tick();
   if(!uploading1377)$fatal(1,"stream");
   native_display_mask=8;tick();if(uploading1377)$fatal(1,"BG enabled");
   native_display_mask=16;tick();if(uploading1377)$fatal(1,"OBJ enabled");
   native_display_mask=0;cycle=0;tick();if(uploading1377)$fatal(1,"next line");
   $display("PASS burst1377 two physical uploads with and without prior lease");
   $finish;
 end
endmodule
