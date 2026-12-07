"""Inject synchronized post-Start NMIs, compare live pins and cold restarts."""
from prepare_cart1154 import *
from play_cart1154 import pad
from test_cart1102 import run,seed
from test_cart1112 import display
import loader_cart1102 as spi
import hashlib,struct,sys,functools
SAMPLES=[7,10,19,22,37,50,55]
SAVE=50

@functools.lru_cache
def history():
    regs={0x5100:3,0x5117:255}
    upper=last=0
    states={}
    events=iter(struct.iter_unpack('<HHB',(OUT/'zrev.ports').read_bytes()))
    item=next(events)
    for frame in range(1,7212):
        while item and item[0]<frame:
            _,a,v=item
            if a<0x5c00:regs[a]=v
            if 0x5120<=a<=0x512b:
                shift=2*(a-0x5120)
                upper=(upper&~(3<<shift))|((regs.get(0x5130,0)&3)<<shift)
                last=(a>>3)&1
            item=next(events,None)
        if frame%60<2:states[frame]=(regs.copy(),upper,last)
    return states

def scene(key):
    state=seed(key,OUT=OUT,mmc5_ram=True)
    state[20]&=~8
    regs,upper,last=history()[int(key[4:])*60]
    def get(a):return regs.get(a,0)
    def pair(a):return get(a)&3
    state[264:296]=bytes(32)
    state[264]=pair(0x5100)|(pair(0x5102)<<2)|(pair(0x5103)<<4)|(pair(0x5104)<<6)
    state[265]=get(0x5105)
    state[270:272]=bytes([get(0x5106),pair(0x5107)])
    state[266:270]=bytes(map(get,range(0x5114,0x5118)))
    state[272:284]=bytes(map(get,range(0x5120,0x512c)))
    state[284:288]=bytes([get(0x5205),get(0x5206),last*2+pair(0x5101)*4+pair(0x5104)*16+pair(0x5130)*64,get(0x5203)])
    struct.pack_into('<Q',state,288,(upper<<32)|(0x3fff<<12)|((get(0x5204)>>7)<<1))
    assert len(state)==22280
    return state

def trial(i,*,OUT=OUT,edition=1154):
    key='zrev'+str(i)
    buttons=pad('zrev',60*i)
    run(key,OUT=OUT,CARTS=CARTS,GAMES={key:GAMES['zrev']},rom=lambda _:rom('zrev'),seed=scene,
        exrom=True,buttons=buttons,pins_only=i!=SAVE)
    display(key,OUT=OUT,name='m5z',edition=edition)
    pins=(OUT/(key+'-pins.txt')).read_bytes()
    (OUT/(key+'-pad.txt')).write_text(f'{60*i} {buttons} {hashlib.sha256(pins).hexdigest()}')

def checkpoint(*,OUT=OUT,BOARD=BOARD):
    key='zrev'+str(SAVE)
    board=BOARD
    tb=(spi.TESTS/'ff3_spi_tb.sv').read_text().split(' initial if(LINK)')[0]
    tb+=(spi.TESTS/'cart1102_spi.svh').read_text()
    tb=tb.replace('2657','2784').replace('2658','2785').replace('2659','2786')
    tb=tb.replace(' nes_checkpoint_spi #',''' wire state_push;
 wire [7:0] state_byte;
 always @(posedge clk)if(state_push)stream_write<={state_byte,stream_write[63:8]};
 nes_checkpoint_spi #''')
    spi.run('checkpoint',board,'ff3_spi_tb',tb,'nes_checkpoint_spi nes_run_observer134',OUT=OUT,scene=key)
    for tool in ('vlib','vlog','vsim'):
        (OUT/f'checkpoint-{tool}.log').replace(OUT/f'{key}-checkpoint-{tool}.log')


def boot(*,OUT=OUT,edition=1154):
    root=OUT
    bus=(spi.TESTS/'namco1099_loader.sv').read_text()
    tb=bus[:bus.index(' nes_rom_spi_check')].replace("8'h92","8'hb7").replace('[20:0]', '[21:0]')
    tb+="""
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
 localparam int N='h100000;
 task automatic frame;
  @(negedge nes);capture=1;
  @(negedge nes);capture=0;owned=1;gen++;
  @(negedge nes);send=1;
  @(negedge nes);send=0;owned=0;
   if(fault!==0 || lease!==1 || permit!==1)$fatal(1,"capture blocked");
   retire=1;@(negedge nes);retire=0;
   if(lease!==0 || fault!==0)$fatal(1,"retire");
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
    if(mem_ready!==1'b1 || immutable!==1'b1 || writing!==1'b0 || epoch!==1)$fatal(1,"lifetime");
    frame();frame();
    packet('h64,N,1);status('h82,N);
    if(mem_ready!==0 || lease!==0 || fault!==0)$fatal(1,"STOP");
   end
   packet('h63,N,0);status('h86,N);
   force top.loaded_bytes=22'h0fffff;
   #1;if(mem_ready!==0)$fatal(1,"partial");
   release top.loaded_bytes;
   repeat(16)@(negedge nes);
   if(mem_ready!==1'b1)$fatal(1,"recovery");
   packet('h64,N,0);status(2,N);
   if(mem_ready!==0 || lease!==0)$fatal(1,"exit");
  end
  $display("PASS 1154 debug and fast boot, capture, retire, retained restart, wrong length, STOP");
  $finish;
 end
endmodule
"""
    files='nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi nes_domain_reset124 nes_source_epoch207 nes_spi_boot nes_capture_lease201'
    spi.run('boot-'+root.name,root/'m5z','namco1099_loader',tb.replace('PASS 1154',f'PASS {edition}'),files,OUT=OUT)


def admission(*,OUT=OUT,edition=1154):
    """Do not bypass ownership by replaying only the inner raster module."""
    root=OUT
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace('dut.','dut.frame.').replace('nes_native_frame201 #(.TILE_QUERY(0)) dut(', """
 bit start_load,go,send,retire;
 wire ready,rom,writing,blocked,lease,permit;
 wire [31:0] epoch;
 nes_source_epoch207 guard(.short_prg(1'b0),.mem_clk(clk),.nes_clk(clk),.reset(reset),.local_reset(!go),
   .load_begin(start_load),.load_valid(1'b0),.loaded(go),.run_enable(go),.loader_fault(1'b0),
   .loaded_bytes(22'h100000),.source_ready(ready),.source_is_rom(rom),.source_writing(writing),.live_epoch(epoch));
 nes_native_capture201 dut(.snapshot_conflict(1'b0),.source_ready(ready),.source_is_rom(rom),
   .source_writing(writing),.live_epoch(epoch),.export_error(4'b0),.reader_drained(1'b1),
   .retire_commit(retire),.retire_generation(generation),.lease_fault(blocked),.lease_valid(lease),.retire_permitted(permit),
""").replace(".release_frame(1'b0)",".release_frame(send)")
    tb=tb.replace('reset=0;repeat(17000)', 'reset=0;start_load=1;tick();start_load=0;go=1;repeat(17000)')
    tb=tb.replace('$finish;',"""
  if(!geometry_valid || blocked!==0)$fatal(1,"bad geometry");
  query=0;send=1;tick();send=0;
  if(lease!==1 || permit!==1 || blocked!==0)$fatal(1,"frame not available");
  retire=1;tick();retire=0;
  if(lease!==0 || blocked!==0)$fatal(1,"bad retirement");
  $display("PASS 1154 live capture and retirement");$finish;
""")
    files='nes_domain_reset124 nes_source_epoch207 nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201 nes_capture_lease201 nes_native_capture201'
    spi.run('admit-'+root.name,root/'m5z','replay1106',tb.replace('PASS 1154',f'PASS {edition}'),files,OUT=OUT,pins=OUT/'zrev50-pins.txt')



def registers(*,OUT=OUT,BOARD=BOARD):
    tb=(spi.TESTS/'cart1113_tb.sv').read_text().replace("prg!=='h3ffff","prg!=='h7ffff")
    tb=tb.replace("addr='h6000;#1;if(ok)$fatal(1,\"RAM exposed\");",'''
  addr='h6000;wr=1;#1;if(ok)$fatal(1,"protected");
  write_reg('h5102,2);write_reg('h5103,1);
  addr='h7fff;wr=1;#1;if(!ok || prg!=='h3c1fff)$fatal(1,"SRAM");wr=0;
  write_reg('h5100,1);write_reg('h5115,'hb2);
  addr='h8000;#1;if(!ok || prg!=='h64000)$fatal(1,"bank");
  write_reg('h5101,3);write_reg('h5130,1);write_reg('h5120,'h23);write_reg('h5130,0);
  ppu='h155;tick();if(chr!=='h248d55)$fatal(1,"high CHR %h",chr);
  write_reg('h5120,'h23);if(chr!=='h208d55)$fatal(1,"low CHR %h",chr);
''')
    tb=tb.replace("and no WRAM","and protected SRAM, PRG and CHR upper latch")
    assert "high CHR" in tb
    spi.run('registers-m5z',BOARD,'ex5s_tb',tb,'nes_exrom_voyage1073 cart_nrom',OUT=OUT)

if __name__=='__main__':
    failed=[]
    for arg in sys.argv[1:] or ['loader','boot','registers',str(SAVE),'spi','admit',*(str(i) for i in SAMPLES if i!=SAVE)]:
        try:
            if arg=='spi':checkpoint()
            elif arg=='boot':boot()
            elif arg=='admit':admission()
            elif arg=='registers':registers()
            elif arg=='loader':spi.loader('m5z',OUT=OUT,CARTS=CARTS)
            elif arg.isdigit():trial(int(arg))
            else:raise ValueError(arg)
        except Exception:
            import traceback
            (OUT/(arg+'-failure.txt')).write_text(traceback.format_exc(),encoding='utf-8')
            failed.append(arg)
    if failed:raise RuntimeError(failed)
