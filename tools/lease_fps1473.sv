// SPDX-License-Identifier: MIT
// Differential lease test against the prior signed-off board source.
module tb_lease1473;
 bit clk,reset,stop,capture_begin,frame_owned,geometry_valid;
 bit [15:0] frame_generation;
 bit export_release;
 bit [3:0] export_error;
 bit source_ready,source_is_rom,source_writing;
 bit [31:0] live_epoch;
 bit reader_drained,retire_commit;
 bit [15:0] retire_generation;
 wire [53:0] a,b;
 reference1473 ref_old(clk,reset,stop,capture_begin,frame_owned,geometry_valid,
   frame_generation,export_release,export_error,source_ready,source_is_rom,
   source_writing,live_epoch,reader_drained,retire_commit,retire_generation,
   a[53],a[52],a[51],a[50],a[49:18],a[17:2],a[1],a[0]);
 nes_capture_lease201 dut(clk,reset,stop,capture_begin,frame_owned,geometry_valid,
   frame_generation,export_release,export_error,source_ready,source_is_rom,
   source_writing,live_epoch,reader_drained,retire_commit,retire_generation,
   b[53],b[52],b[51],b[50],b[49:18],b[17:2],b[1],b[0]);
 integer checked,overlap,retired;
 task automatic compare_all;
   if({a[53:50],a[17:0],ref_old.capturing}!=={b[53:50],b[17:0],dut.capturing})
      $fatal(1,"control mismatch %d",checked);
   if(a[52] && a[49:18]!==b[49:18])$fatal(1,"lease identity");
   if(a[52] && dut.capturing)overlap++;
   if(a[51] && retire_commit && retire_generation==a[17:2])retired++;
   checked++;
 endtask
 task automatic tick;
   #2;if(!reset)compare_all();clk=1;#2;clk=0;compare_all();
 endtask
 task automatic init_state;
   reset=1;stop=0;capture_begin=0;frame_owned=0;geometry_valid=1;
   frame_generation=$urandom;export_release=0;export_error=0;
   source_ready=1;source_is_rom=1;source_writing=0;live_epoch=$urandom;
   reader_drained=1;retire_commit=0;retire_generation=0;
   tick();reset=0;
 endtask
 task automatic start_frame;
   capture_begin=1; tick(); capture_begin=0;
 endtask
 task automatic finish_frame;
   frame_generation++;frame_owned=1;export_release=1;
   tick();frame_owned=0;export_release=0;
 endtask
 initial begin
   checked=0;overlap=0;retired=0;
   for(int i=0;i<5000;i++)begin
    init_state();
    start_frame();finish_frame();start_frame();
    if(!a[52] || a[0])$fatal(1,"overlap");
    retire_generation=frame_generation;
    case(i%8)
     0:begin retire_commit=1;tick();retire_commit=0;finish_frame();if(!b[52])$fatal(1,"next");end
     1:begin live_epoch^=1<<(i%32);tick();if(!b[0] || b[52])$fatal(1,"epoch");end
     2:begin source_writing=1;tick();if(!b[0])$fatal(1,"writing");end
     3:begin reader_drained=0;retire_commit=1;tick();if(!b[0])$fatal(1,"drain");end
     4:begin retire_generation++;retire_commit=1;tick();if(!b[0])$fatal(1,"generation");end
     5:begin finish_frame();if(!b[0])$fatal(1,"early export");end
     6:begin source_ready=0;tick();if(!b[0])$fatal(1,"unavailable");end
     7:begin stop=1;tick();if(b[0] || b[52] || dut.capturing)$fatal(1,"stop");end
    endcase
    for(int j=0;j<24;j++)begin
      {stop,capture_begin,frame_owned,geometry_valid,export_release,source_ready,
       source_is_rom,source_writing,reader_drained,retire_commit}=$urandom;
      if($urandom_range(2)==0)live_epoch=$urandom;
      if($urandom_range(2)==0)frame_generation++;
      export_error=$urandom_range(1);
      retire_generation=$urandom_range(1)?frame_generation:a[17:2];
      tick();
    end
   end
   if(overlap<5000 || retired<625)$fatal(1,"coverage");
   $display("PASS lease checks=%d overlap=%d retire=%d",checked,overlap,retired);$finish;
 end
endmodule
