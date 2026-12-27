# SPDX-License-Identifier: MIT
"""MMC5 PRG alias, cold and retained boot, capture, in-game save and restore."""
import sys,shutil
from prepare_boards1338 import OUT,TREE,LARGE,SMALL
from play_boards1338 import GAMES,CARTS,SCENES,CAP,small,rom
from test_cart1102 import run,seed
from test_boards1311 import change
import loader_cart1102 as spi


def scene(key,source=CAP):
    state=seed(key,OUT=source)
    assert state[5*8]&16
    state[2*8+4]&=~8
    return state

def replay(key,board,root):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace(" dut("," dut(.snapshot_conflict(1'b0),")
    spi.run('replay-1338-'+key,board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=root,pins=root/(key+'-pins.txt'))

def play(root,key,boot=False,paired=False):
    game=SCENES[key]
    name,crc=GAMES[game]
    legacy=root.name=='cross'
    tree=name if legacy else TREE
    short=int(name=='m5s')
    if legacy:shutil.copytree(SMALL if short else LARGE,root/tree,dirs_exist_ok=True)
    def adapt(tb):
        if not legacy:
            for unit in ('nes_probe core(', 'nes_rom_early service('):
                tb=change(tb,unit,unit+f".mu_small(1'b{short}),")
        if not boot:return tb
        vector=(1<<CARTS[name][1])-4
        tb=change(tb,'reg tracking=0;',f"""reg tracking=0;
 bit vec_lo,vec_hi;
 always @(posedge clk)if(tracking && core.rom_cpu_sample)begin
  if(ca=={vector})vec_lo<=1;
  if(ca=={vector+1} && vec_lo)vec_hi<=1;
 end""")
        return tb[:tb.index(' $readmemh("slot.hex",checkpoint);')]+"""
 repeat(8)@(negedge clk);reset=0;
 wait(init_done);repeat(4)@(negedge clk);boot_hold=0;tracking=1;
 wait(cpu_reads>=256);
 if(!vec_hi || loads || restored)$fatal(1,"invalid reset capture");
 $display("PASS reset vector and 256 ROM reads");$finish;
end
initial begin repeat(360000)@(posedge clk);$fatal(1,"no ROM reads");end
endmodule"""
    run(key,OUT=root,GAMES={key:(tree,crc)},CARTS={tree:CARTS[name]},
        seed=lambda k:scene(k,OUT/'paired' if paired else CAP),rom=lambda _:rom(game),
        buttons=small.pad('dq3',2220) if short else 16,adapt=adapt,pins_only=legacy or paired,record_trace=True,boot_only=boot)
    if boot:
        shutil.copyfile(root/f'{key}-vsim.log',root/f'cold-{game}-vsim.log')
    else:replay(key,root/tree,root)
    print('PASS',root.name,key,'boot' if boot else 'scene',flush=True)


def checkpoint(root,key):
    spi.checkpoint(OUT=root,CARTS={TREE:CARTS[GAMES[SCENES[key]][0]]},cart_name=TREE,scene=key,words=2785)
    shutil.copyfile(root/'checkpoint-vsim.log',root/f'{key}-checkpoint-vsim.log')
    print('PASS SPI',key,flush=True)


def boot(root,name,*,banked=False):
    short=int(name=='m5s')
    bus=(spi.TESTS/'namco1099_loader.sv').read_text()
    tb=bus[:bus.index(' nes_rom_spi_check')].replace("8'h92",f"8'h{CARTS[name][0]:02x}")
    tb+="""
 wire mu_small;
 bit nes=0;
 always #23 nes=!nes;
 wire mem_ready,immutable,writing;
 wire [31:0] epoch;
 wire local_reset=reset || !running;
 nes_spi_boot top(.mu_small(mu_small),.clk(nes),.mem_clk(clk),.reset(reset),.source_local_reset207(local_reset),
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
  begin
   if(fault!==0 || lease!==1 || permit!==1)$fatal(1,"capture blocked");
   retire=1;@(negedge nes);retire=0;
   if(lease!==0 || fault!==0)$fatal(1,"retire");
  end
 endtask
 initial begin
  restart();packet('h65,0,0);if(rx[1]!=='hcd)$fatal(1,"identity");
  packet('h60,0,2);if(!spi_failed || ready)$fatal(1,"legacy");
  restart();packet('h60,0,@BEGIN@);packet('h60,0,@OTHER@);
  if(!spi_failed || mu_small!==@SHORT@)$fatal(1,"changed geometry");
  for(int fast=0;fast<=1;fast++)begin
   restart();packet('h60,0,@BEGIN@+fast);
   if(mu_small!==@SHORT@)$fatal(1,"geometry");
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
    if(mem_ready!==1 || immutable!==1 || writing!==0 || epoch!==1)$fatal(1,"lifetime");
    frame();frame();
    packet('h64,N,1);status('h82,N);
    if(mem_ready!==0 || lease!==0 || fault!==0)$fatal(1,"STOP");
   end
   packet('h63,N,0);status('h86,N);
   force top.loaded_bytes=21'h07ffff;
   #1;if(mem_ready!==0)$fatal(1,"partial");
   force top.loaded_bytes=21'h180000-N;
   #1;if(mem_ready!==0)$fatal(1,"opposite size");
   release top.loaded_bytes;
   repeat(16)@(negedge nes);
   if(mem_ready!==1)$fatal(1,"recovery");
   packet('h64,N,0);status(2,N);
   if(mem_ready!==0 || lease!==0)$fatal(1,"exit");
  end
  $display("PASS 1338 debug and fast boot, capture, retire, retained restart, wrong length, STOP");
  $finish;
 end
endmodule
"""
    files='nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi nes_domain_reset124 nes_source_epoch207 nes_spi_boot nes_capture_lease201'
    tb=tb.replace('@BEGIN@',str(66+4*short)).replace('@OTHER@',str(70-4*short)).replace('@SHORT@',str(short))
    if banked:
        tb=tb.replace("8'h84","8'hc1").replace("'hcd)","'hc1)")
        tb=tb.replace("packet('h60,0,66", "packet('h60,0,2")
        tb=tb.replace("packet('h60,0,2);if(!spi_failed", "packet('h60,0,66);if(!spi_failed")
    if not short:tb=tb.replace("N='h80000","N='h100000")
    spi.run('boot-'+name,root/TREE,'namco1099_loader',tb,files,OUT=root)

def admission(root,key):
    """Do not bypass ownership by replaying only the inner raster module."""
    short=int(SCENES[key]=='dq3')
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
    tb=tb.replace("guard(.mem_clk", f"guard(.mu_small(1'b{short}),.mem_clk")
    if not short:tb=tb.replace("21'h080000","21'h100000")
    tb=tb.replace('$finish;',"""
  if(!geometry_valid || blocked!==0)$fatal(1,"bad geometry");
  query=0;send=1;tick();send=0;
  if(lease!==1 || permit!==1 || blocked!==0)$fatal(1,"frame not available");
  retire=1;tick();retire=0;
  if(lease!==0 || blocked!==0)$fatal(1,"bad retirement");
  $display("PASS 1338 live capture and retirement");$finish;
""")
    files='nes_domain_reset124 nes_source_epoch207 nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201 nes_capture_lease201 nes_native_capture201'
    spi.run('admit-'+key,root/TREE,'replay1106',tb,files,OUT=root,pins=root/(key+'-pins.txt'))

def cartridge(b,short,legacy=False):
    tb=(spi.TESTS/'cart1118_tb.sv').read_text().split(' task reload')[0].replace('@SHORT@','0')
    tb=tb.replace('.Savestate_MAPRAMAddr(', ".Savestate_MAPRAMactive(1'b0),.Savestate_MAPRAMAddr(")
    if not legacy:
        mask=0x7ffff if short else 0xfffff
        tb=change(tb,'cart_top dut(',f"cart_top dut(.prg_mask(21'h{mask:x}),")
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    return units+tb


def guards(root):
    for name in CARTS:
        boot(root,name)
        short=name=='m5s'
        tb=cartridge(root/TREE,short)
        tb+="""
 initial begin
  tick();reset=0;addr='hfffc;#1;
  if(!ok || prg!=='h7fffc)$fatal(1,"vector");
  put('h5100,1);put('h5117,'hbe);
  for(int i=0;i<128;i++)begin
   put('h5115,128|i);
   for(int q=0;q<4;q++)begin
    addr='h8000+q*8192+'h1fff;#1;
    if(!ok || prg!==((q<2 ? (i&62) : 60)+q)*8192+8191)$fatal(1,"PRG %h",prg);
   end
  end
  addr='h7fff;wr=1;#1;if(ok)$fatal(1,"protected");
  put('h5102,2);put('h5103,1);
  addr='h7fff;wr=1;#1;if(!ok || prg!=='h3c1fff)$fatal(1,"RAM");
  put('h5104,2);put('h5c00,'h96);put('h5fff,'h37);
  addr='h5c00;tick();if(!drive || dout!=='h96)$fatal(1,"ExRAM start");
  addr='h5fff;tick();if(!drive || dout!=='h37)$fatal(1,"ExRAM end");
  put('h5105,'h44);
  for(int i=0;i<4;i++)begin
   ppu='h2000+i*1024;#1;if(a10!==i[0])$fatal(1,"mirror");
  end
  for(int i=0;i<8192;i++)begin
   ppu=i;#1;if(chr!=='h200000+i || hint!==chr)$fatal(1,"CHR");
  end
  $display("PASS MMC5 vector, 512 PRG windows, RAM protection, ExRAM, mirroring, 8192 CHR addresses");
  $finish;
 end
endmodule
"""
        if not short:tb=tb.replace("'h7fffc","'hffffc").replace("i&62","i&126")
        spi.run('registers-'+name,root/TREE,'cart1118_tb',tb,'',OUT=root)
    for key in SCENES:admission(root,key)


def streams(root):
    for game,(name,_) in GAMES.items():
        for legacy in (False,True):
            dest=OUT/'cross' if legacy else root
            b=dest/(name if legacy else TREE)
            tb=cartridge(b,name=='m5s',legacy)+"""
 int fd,a,v,frames,writes,windows;
 initial begin
  tick();reset=0;
  fd=$fopen("pins.txt","r");
  while($fscanf(fd,"%d",a)==1)begin
   if(a)begin
    if($fscanf(fd,"%d",v)!=1)$fatal;
    put(a,v);writes++;
   end else begin
    for(int k=0;k<4;k++)begin
     if($fscanf(fd,"%d",v)!=1)$fatal;
     addr='h8000+(k<<13);#1;
     if(v!=255)begin
      if(!ok || prg!==(v<<13))$fatal(1,"frame %d addr %h expected %d got %h",frames,addr,v,prg);
      windows++;
     end
    end
    frames++;
   end
  end
  if(frames!=7212 || !writes || windows<frames)$fatal;
  $display("PASS MMC5 stream frames=%0d writes=%0d windows=%0d",frames,writes,windows);$finish;
 end
endmodule
"""
            spi.run('stream-'+game,b,'cart1118_tb',tb,'',OUT=dest,pins=OUT/'streams'/game/'bus.txt')


if __name__=='__main__':
    root=OUT/sys.argv[1]
    errors=[]
    for key in sys.argv[2:] or ['cold',*SCENES,'checkpoint','cross','guards','streams','paired']:
        try:
            if key=='cold':
                for k in SCENES:play(root,k,True)
            elif key=='cross':
                (OUT/'cross').mkdir(exist_ok=True)
                for k in SCENES:play(OUT/'cross',k)
            elif key=='checkpoint':
                for k in SCENES:checkpoint(root,k)
            elif key=='guards':guards(root)
            elif key=='streams':streams(root)
            elif key=='paired':
                folder=root/'paired'
                shutil.copytree(root/TREE,folder/TREE,dirs_exist_ok=True)
                for sub in (folder,folder/'cross'):
                    play(sub,'dq337',paired=True)
            else:play(root,key)
        except Exception:
            import traceback
            traceback.print_exc()
            errors.append(key)
    if errors:raise SystemExit(str(errors))
