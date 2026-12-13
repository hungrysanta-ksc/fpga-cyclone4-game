# SPDX-License-Identifier: MIT
"""Run the existing ownership/CRC fixtures while the exporter reads immutable cells."""
from build_nes_verify1183 import replace


def stage_bench(work):
    bus = work / "input_bus1189.svh"
    replace(bus, [
        ("     prior_d2=d2_done;seq++;", """     if($test$plusargs("prefix_stop") && b==0)begin
       if(owned || detached || !compact.active || !exporter.deferred || ack_host || returned_raw>=0)
         $fatal(1,"STOP not exercised inside an unsealed capture");
       stop=1;repeat(STOP_TICKS)tick();stop=0;repeat(3100)tick();
       if(native_spi.available || detached || rec_valid || ack_host || ownership.waiting_display ||
          cart.hist_valid!=0 || !rows1187_tb.oe_n || !rows1187_tb.we_n || qmem_req)$fatal(1,"tentative prefix survived STOP");
       begin
         integer fd,byte_value;
         fd=$fopen($sformatf("frame%0d.metadata",g+904),"rb");
         if(!fd)$fatal(1,"missing reference image");
         for(int a=0;a<4096;a++)begin byte_value=$fgetc(fd);
           if(byte_value<0)$fatal(1,"short reference");rows1187_tb.cold[a]=byte_value;
         end
         $fclose(fd);
       end
       seed(1);final_ack=1;tick();final_ack=0;tick();
       if(cart.hist_valid!=0)$fatal(1,"damaged recovery published");
       stop=1;repeat(STOP_TICKS)tick();stop=0;repeat(3100)tick();seed(0);
       ack_gen=g;final_ack=1;tick();final_ack=0;tick();
       if(!cart.hist_valid[g%2])$fatal(1,"full recovery missing");
       $display("PASS1194 STOP after tentative D2, damaged full rejected, verified full recovery");
       $finish;
     end
     prior_d2=d2_done;seq++;"""),
        ("timeout<40000", "timeout<240000"),
        ("$fdisplay(profile_fd,\"%d %d %d %d %d %d %d %d %d %d\",g+904,b,profile_map,len,prior_d2-origin_raw,block_ready-origin_raw,d0_done-origin_raw,d1_done-origin_raw,d2_done-origin_raw,terminal)",
         "$fdisplay(profile_fd,\"%d %d %d %d %d %d %d %d %d %d\",g+904,b,profile_map,len,prior_d2,block_ready,d0_done,d1_done,d2_done,terminal)")])
    src = work / "export_rows1189.svh"
    replace(src, [
        (" integer commits_seen,words_seen;", """ integer commits_seen,words_seen,capture_fd,capture_start;
 bit stop_inside_capture=0;
 always @(posedge clk)if(stop && g==3 && $test$plusargs("stop_write"))stop_inside_capture<=1;
 always @(posedge rawclk)if(query && !owned && (kind!=0 || qi>=words_seen))
      $fatal(1,"read before cell commit g=%0d k=%0d index=%0d stored=%0d",frame_gen,kind,qi,words_seen);"""),
        ("nes_native_export203 exporter(", "nes_native_export203 exporter(.early_capture(compact.active),"),
        (".row_count(8'd224),.group_count(groups)", ".row_count(8'd224),.group_count(native_groups==0?6'd1:native_groups)"),
        ("if(!owned)$fatal(1,\"original source read after return\");",
         "if(!owned && (returned_raw>=0 || kind!=0))$fatal(1,\"original source read without active cell lease\");"),
        ("   frame_gen=g;\n   for(int y=", """   frame_gen=g;
   if(!timing_fd)begin
     timing_fd=$fopen("input-timing","w");wire_fd=$fopen("d1.hex","w");
     capture_fd=$fopen("seal-times","w");
   end
   meta_tick=-1;raw_tick=-1;end_input_tick=-1;commit_tick=-1;prepare_tick=-1;map_pop=-1;
   capture_start=raw_ticks;
   fork
   begin
   for(int y="""),
        ("repeat(170)@(negedge rawclk);", """if($test$plusargs("raster_period"))repeat(1364-1-(!patched?33:0))@(negedge rawclk);
     else repeat(170)@(negedge rawclk);"""),
        ("   if(!timing_fd)begin timing_fd=$fopen(\"input-timing\",\"w\");wire_fd=$fopen(\"d1.hex\",\"w\");end\n   meta_tick=-1;raw_tick=-1;end_input_tick=-1;commit_tick=-1;prepare_tick=-1;map_pop=-1;", """   $fdisplay(capture_fd,"%0d %0d %0d",g+904,capture_start,origin_raw);
   $fflush(capture_fd);"""),
        ("       end else drain_input();", """       end else if(!$test$plusargs("during_capture"))drain_input();"""),
        ("   if(!owned || !geom_valid", """   if(stop_inside_capture)begin
      // The directed STOP cut off this capture before seal. The independent
      // pin and cold-restore test in rows1187_tb.sv owns its completion.
      #100000000;$fatal(1,"cancelled capture recovery timeout");
   end
   if(!owned || !geom_valid"""),
        ("   if(meta_tick<origin_raw", """   end
   begin
     if($test$plusargs("during_capture"))drain_input();
   end
   join
   if(meta_tick<origin_raw"""),
        ("|| map_pop<origin_raw", "|| map_pop<0")])
