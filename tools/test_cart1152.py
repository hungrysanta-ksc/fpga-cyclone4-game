"""Exercise the board's actual SPI boot, content lifetime and frame lease together."""
from prepare_cart1152 import OUT,PRIOR
import loader_cart1102 as spi

def trial(old):
    root=PRIOR if old else OUT
    bus=(spi.TESTS/'namco1099_loader.sv').read_text()
    tb=bus[:bus.index(' nes_rom_spi_check')].replace("8'h92","8'hb5")
    tb+="""
 localparam bit OLD=@OLD@;
 bit nes=0;
 always #23 nes=!nes;
 wire mem_ready,immutable,writing;
 wire [31:0] epoch;
 wire local_reset=reset || !running;
 nes_spi_boot top(.clk(nes),.mem_clk(clk),.reset(reset),.source_local_reset207(local_reset),
  .read_reset(local_reset),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.spi_miso(miso),
  .load_ready(ready),.loaded(loaded),.run_enable(running),.loaded_bytes(count),
  .boot_fault(failed),.spi_fault(spi_failed),.boot_error(error),
  .source_ready204(mem_ready),.source_rom204(immutable),.source_write204(writing),.source_epoch204(epoch),
  .rom_request(1'b0),.rom_address(22'b0),.psram_oe(oe),.psram_data(psram_data));
 wire check_fault_wire=top.check_fault;
 bit capture,owned,send,retire;
 bit [15:0] gen;
 wire fault,lease,permit;
 nes_capture_lease201 view(.clk(nes),.reset(local_reset),.stop(!running),.capture_begin(capture),
  .frame_owned(owned),.geometry_valid(owned),.frame_generation(gen),.export_release(send),.export_error(4'b0),
  .source_ready(mem_ready),.source_is_rom(immutable),.source_writing(writing),.live_epoch(epoch),
  .reader_drained(1'b1),.retire_commit(retire),.retire_generation(gen),
  .lease_valid(lease),.retire_permitted(permit),.fault(fault));
"""
    tb+=bus[bus.index(' byte rx'):bus.index(' int prg,n,seen;')].replace('|| check_fault','|| check_fault_wire')
    tb+="""
 localparam int N='h80000;
 task automatic frame;
  @(negedge nes);capture=1;
  @(negedge nes);capture=0;owned=1;gen++;
  @(negedge nes);send=1;
  @(negedge nes);send=0;owned=0;
  if(OLD)begin
   if(fault!==1 || lease!==0 || permit!==0)$fatal(1,"expected blocked lease");
  end else begin
   if(fault!==0 || lease!==1 || permit!==1)$fatal(1,"capture blocked");
   retire=1;@(negedge nes);retire=0;
   if(lease!==0 || fault!==0)$fatal(1,"retire");
  end
 endtask
 initial begin
  for(int fast=0;fast<=1;fast++)begin
   restart();packet('h60,0,2+fast);
   // Skip the middle writes, then issue the last real write and checked read.
   if(!fast)begin
    @(negedge clk);top.boot.loader.loaded_bytes=N-1;top.boot.loader.low_full=1;
    packet('h61,N-1,'h5a);#1000;
   end
   packet('h62,N,0);
   if(!fast)begin
    status(2,N);packet('h66,0,0);readback(0);
    @(negedge clk);top.control.check_next=N-1;
    readback(N-1);packet('h69,N,0);
   end
   status('h82,N);
   if(mem_ready!==0)$fatal(1,"early");
   repeat(2)begin
    packet('h63,N,0);status('h86,N);
    repeat(16)@(negedge nes);
    $display("START fast=%d bytes=%h ready=%b write=%b epoch=%h",fast,count,mem_ready,writing,epoch);
    if(mem_ready!==!OLD || immutable!==!OLD || writing!==OLD || epoch!==1)$fatal(1,"lifetime");
    frame();if(!OLD)frame();
    packet('h64,N,1);status('h82,N);
    if(mem_ready!==0 || lease!==0 || fault!==0)$fatal(1,"STOP");
   end
   packet('h63,N,0);status('h86,N);
   force top.loaded_bytes=21'h07ffff;
   #1;if(mem_ready!==0)$fatal(1,"partial");
   release top.loaded_bytes;
   repeat(16)@(negedge nes);
   if(mem_ready!==!OLD)$fatal(1,"recovery");
   packet('h64,N,0);status(2,N);
   if(mem_ready!==0 || lease!==0)$fatal(1,"exit");
  end
  if(OLD)$display("PASS reproduced 1151 blocked capture after START");
  else $display("PASS 1152 debug and fast boot, capture, retire, retained restart, wrong length, STOP");
  $finish;
 end
endmodule
"""
    files='nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi nes_domain_reset124 nes_source_epoch207 nes_spi_boot nes_capture_lease201'
    spi.run('boot-'+root.name,root/'m5s','namco1099_loader',tb.replace('@OLD@',str(int(old))),files,OUT=OUT)

def gameplay():
    # Only the admission logic changed. Reuse the same synchronized NMI seeds.
    from pathlib import Path
    from shutil import copyfile
    import test_cart1151 as play
    key='dq3'+str(play.SAVE)
    (OUT/'following').mkdir(exist_ok=True)
    for base in (Path('.'),Path('following')):
        for ext in ('.trace','.png'):
            copyfile(PRIOR/base/(key+ext),OUT/base/(key+ext))
    play.OUT=OUT
    play.loader()
    play.registers()
    play.trial(play.SAVE)

def admission(old):
    """Do not bypass ownership by replaying only the inner raster module."""
    root=PRIOR if old else OUT
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace('dut.','dut.frame.').replace('nes_native_frame201 #(.TILE_QUERY(0)) dut(', """
 bit start_load,go,send,retire;
 wire ready,rom,writing,blocked,lease,permit;
 wire [31:0] epoch;
 nes_source_epoch207 guard(.mem_clk(clk),.nes_clk(clk),.reset(reset),.local_reset(!go),
   .load_begin(start_load),.load_valid(1'b0),.loaded(go),.run_enable(go),.loader_fault(1'b0),
   .loaded_bytes(21'h080000),.source_ready(ready),.source_is_rom(rom),.source_writing(writing),.live_epoch(epoch));
 nes_native_capture201 dut(.snapshot_conflict(1'b0),.source_ready(ready),.source_is_rom(rom),
   .source_writing(writing),.live_epoch(epoch),.export_error(4'b0),.reader_drained(1'b1),
   .retire_commit(retire),.retire_generation(generation),.lease_fault(blocked),.lease_valid(lease),.retire_permitted(permit),
""").replace(".release_frame(1'b0)",".release_frame(send)")
    tb=tb.replace('reset=0;repeat(17000)', 'reset=0;start_load=1;tick();start_load=0;go=1;repeat(17000)')
    if old:
        tb=tb.replace('if(count<76000 || !owned)$fatal;', """
  if(count<76000 || blocked!==1 || lease!==0 || permit!==0)$fatal(1,"expected lease fault");
  $display("PASS 1151 lease fault with gameplay pixels");$finish;
""")
    else:
        tb=tb.replace('$finish;',"""
  if(!geometry_valid || blocked!==0)$fatal(1,"bad geometry");
  query=0;send=1;tick();send=0;
  if(lease!==1 || permit!==1 || blocked!==0)$fatal(1,"frame not available");
  retire=1;tick();retire=0;
  if(lease!==0 || blocked!==0)$fatal(1,"bad retirement");
  $display("PASS 1152 live capture and retirement");$finish;
""")
    files='nes_domain_reset124 nes_source_epoch207 nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201 nes_capture_lease201 nes_native_capture201'
    spi.run('admit-'+root.name,root/'m5s','replay1106',tb,files,OUT=OUT,pins=PRIOR/'dq337-pins.txt')

if __name__=='__main__':
    trial(True)
    trial(False)
    admission(True)
    admission(False)
    gameplay()
