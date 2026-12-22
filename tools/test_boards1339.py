# SPDX-License-Identifier: MIT
"""SH2 mixed CHR, cold and retained boot, capture, in-game save and restore."""
import sys,struct,shutil
from prepare_boards1339 import OUT,TREE,LARGE,SMALL
from play_boards1339 import GAMES,CARTS,SCENES,CAP,rom
from test_cart1102 import run,seed
from test_boards1311 import change
import loader_cart1102 as spi


def scene(key):
    state=seed(key,OUT=CAP)
    assert state[5*8]&16
    state[2*8+4]&=~8
    # SH2 keeps full register bytes. $FD/$FE latch state is in MAP3.
    meta=list(map(int,(CAP/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    regs=meta[-8:]
    word=struct.unpack_from('<Q',state,33*8)[0]&((1<<39)-1)
    struct.pack_into('<Q',state,33*8,word|(regs[0]<<39)|(regs[1]<<47)|(regs[2]<<55))
    struct.pack_into('<Q',state,35*8,meta[14]<<50)
    del state[4880:8976]
    state[4:8]=(4292).to_bytes(4,'little')
    return state

def replay(key,board,root):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace(" dut("," dut(.snapshot_conflict(1'b0),")
    spi.run('replay-1339-'+key,board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=root,pins=root/(key+'-pins.txt'))

def play(root,key,boot=False):
    game=SCENES[key]
    name,crc=GAMES[game]
    legacy=root.name=='cross'
    tree=name if legacy else TREE
    short=int(name=='m165')
    if legacy:shutil.copytree(SMALL if short else LARGE,root/tree,dirs_exist_ok=True)
    def adapt(tb):
        page='220' if legacy and short else '23b'
        tb=tb.replace("10'h200", "10'h"+page)
        if not legacy:
            for unit in ('nes_probe core(', 'nes_rom_early service('):
                tb=change(tb,unit,unit+f".sh_small(1'b{short}),")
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
    run(key,OUT=root,GAMES={key:(tree,crc)},CARTS={tree:CARTS[name]},seed=scene,rom=lambda _:rom(game),
        buttons=0,adapt=adapt,pins_only=legacy,record_trace=True,boot_only=boot)
    if boot:
        shutil.copyfile(root/f'{key}-vsim.log',root/f'cold-{game}-vsim.log')
    else:replay(key,root/tree,root)
    print('PASS',root.name,key,'boot' if boot else 'scene',flush=True)


def checkpoint(root,key):
    spi.checkpoint(OUT=root,CARTS={TREE:CARTS[GAMES[SCENES[key]][0]]},cart_name=TREE,scene=key,words=2146)
    shutil.copyfile(root/'checkpoint-vsim.log',root/f'{key}-checkpoint-vsim.log')
    print('PASS SPI',key,flush=True)


def boot(root,name):
    short=int(name=='m165')
    bus=(spi.TESTS/'namco1099_loader.sv').read_text()
    tb=bus[:bus.index(' nes_rom_spi_check')].replace("8'h92",f"8'h{CARTS[name][0]:02x}")
    tb+="""
 wire sh_small;
 bit nes=0;
 always #23 nes=!nes;
 wire mem_ready,immutable,writing;
 wire [31:0] epoch;
 wire local_reset=reset || !running;
 nes_spi_boot top(.sh_small(sh_small),.clk(nes),.mem_clk(clk),.reset(reset),.source_local_reset207(local_reset),
  .read_reset(local_reset),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.spi_miso(miso),
  .load_ready(ready),.loaded(loaded),.run_enable(running),.loaded_bytes(count),
  .boot_fault(failed),.spi_fault(spi_failed),.boot_error(error),
  .source_ready204(mem_ready),.source_rom204(immutable),.source_write204(writing),.source_epoch204(epoch),
  .rom_request(1'b0),.rom_address(22'b0),.psram_oe(oe),.psram_data(psram_data));
 wire check_fault_wire=top.check_fault;
 always @(posedge clk) if(top.check_response)begin
  if(top.check_response_address!==top.check_address ||
     top.boot.check_pins!==(top.check_address[19] ?
       {4'h8,top.check_address[17:4],top.check_address[2:0],top.check_address[3]} :
       {2'b00,top.check_address}))
   $fatal(1,"independent read address %h",top.check_address);
 end
 bit capture,owned,send,retire;
 bit [15:0] gen;
 wire fault,lease,permit;
 nes_capture_lease201 view(.clk(nes),.reset(local_reset),.stop(!running),.capture_begin(capture),
  .frame_owned(owned),.geometry_valid(owned),.frame_generation(gen),.export_release(send),.export_error(4'b0),
  .source_ready(mem_ready),.source_is_rom(immutable),.source_writing(writing),.live_epoch(epoch),
  .reader_drained(1'b1),.retire_commit(retire),.retire_generation(gen),
  .lease_valid(lease),.retire_permitted(permit),.fault(fault));
"""
    tb=tb.replace('[20:0] count','[19:0] count')
    tb+=bus[bus.index(' byte rx'):bus.index(' int prg,n,seen;')].replace('|| check_fault','|| check_fault_wire')
    tb+="""
 localparam int N='ha0000;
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
  restart();packet('h65,0,0);if(rx[1]!=='hce)$fatal(1,"identity");
  packet('h60,0,2);if(!spi_failed || ready)$fatal(1,"legacy");
  restart();packet('h60,0,@BEGIN@);packet('h60,0,@OTHER@);
  if(!spi_failed || sh_small!==@SHORT@)$fatal(1,"changed geometry");
  for(int fast=0;fast<=1;fast++)begin
   restart();packet('h60,0,@BEGIN@+fast);
   if(sh_small!==@SHORT@)$fatal(1,"geometry");
   // Skip the middle writes, then issue the last real write and checked read.
   if(!fast)begin
    @(negedge clk);top.boot.loader.loaded_bytes='h7ffff;top.boot.loader.low_full=1;
    packet('h61,'h7ffff,'h41);#1000;
    packet('h61,'h80000,'h42);#1000;
    if(count!=='h80001 || spi_failed || failed)$fatal(1,"CHR start");
    if(!@SHORT@)begin
     @(negedge clk);top.boot.loader.loaded_bytes='h9ffff;top.boot.loader.low_full=1;
     packet('h61,'h9ffff,'h43);#1000;
     if(count!=='ha0000 || !ready || spi_failed || failed)$fatal(1,"early end");
    end
    @(negedge clk);top.boot.loader.loaded_bytes=N-1;top.boot.loader.low_full=1;
    packet('h61,N-1,'h5a);#1000;
   end
   packet('h62,N,0);
   if(!fast)begin
    status(2,N);packet('h66,0,0);readback(0);
    @(negedge clk);top.control.check_next='h7ffff;
    readback('h7ffff);readback('h80000);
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
   force top.loaded_bytes=20'h9ffff;
   #1;if(mem_ready!==0)$fatal(1,"partial");
   force top.loaded_bytes=20'h60000^N;
   #1;if(mem_ready!==0)$fatal(1,"opposite size");
   release top.loaded_bytes;
   repeat(16)@(negedge nes);
   if(mem_ready!==1)$fatal(1,"recovery");
   packet('h64,N,0);status(2,N);
   if(mem_ready!==0 || lease!==0)$fatal(1,"exit");
  end
  $display("PASS 1339 debug and fast boot, capture, retire, retained restart, wrong length, STOP");
  $finish;
 end
endmodule
"""
    files='nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi nes_domain_reset124 nes_source_epoch207 nes_spi_boot nes_capture_lease201'
    tb=tb.replace('@BEGIN@',str(66+4*short)).replace('@OTHER@',str(70-4*short)).replace('@SHORT@',str(short))
    if not short:tb=tb.replace("N='ha0000","N='hc0000")
    spi.run('boot-'+name,root/TREE,'namco1099_loader',tb,files,OUT=root)

def admission(root,key):
    """Do not bypass ownership by replaying only the inner raster module."""
    short=int(key=='v43')
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace('dut.','dut.frame.').replace('nes_native_frame201 #(.TILE_QUERY(0)) dut(', """
 bit start_load,go,send,retire;
 wire ready,rom,writing,blocked,lease,permit;
 wire [31:0] epoch;
 nes_source_epoch207 guard(.mem_clk(clk),.nes_clk(clk),.reset(reset),.local_reset(!go),
   .load_begin(start_load),.load_valid(1'b0),.loaded(go),.run_enable(go),.loader_fault(1'b0),
   .loaded_bytes(20'ha0000),.source_ready(ready),.source_is_rom(rom),.source_writing(writing),.live_epoch(epoch));
 nes_native_capture201 dut(.snapshot_conflict(1'b0),.source_ready(ready),.source_is_rom(rom),
   .source_writing(writing),.live_epoch(epoch),.export_error(4'b0),.reader_drained(1'b1),
   .retire_commit(retire),.retire_generation(generation),.lease_fault(blocked),.lease_valid(lease),.retire_permitted(permit),
""").replace(".release_frame(1'b0)",".release_frame(send)")
    tb=tb.replace('reset=0;repeat(17000)', 'reset=0;start_load=1;tick();start_load=0;go=1;repeat(17000)')
    tb=tb.replace("guard(.mem_clk", f"guard(.sh_small(1'b{short}),.mem_clk")
    if not short:tb=tb.replace("20'ha0000","20'hc0000")
    tb=tb.replace('$finish;',"""
  if(!geometry_valid || blocked!==0)$fatal(1,"bad geometry");
  query=0;send=1;tick();send=0;
  if(lease!==1 || permit!==1 || blocked!==0)$fatal(1,"frame not available");
  retire=1;tick();retire=0;
  if(lease!==0 || blocked!==0)$fatal(1,"bad retirement");
  $display("PASS 1339 live capture and retirement");$finish;
""")
    files='nes_domain_reset124 nes_source_epoch207 nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201 nes_capture_lease201 nes_native_capture201'
    spi.run('admit-'+key,root/TREE,'replay1106',tb,files,OUT=root,pins=root/(key+'-pins.txt'))

def cartridge(b,short,legacy=False):
    def sources(tb):
        if not legacy:
            mask=0x1ffff if short else 0x3ffff
            tb=change(tb,'cart_top cart(',f"cart_top cart(.chr_mask(20'h{mask:x}),")
        return (b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'+tb
    return sources


def guards(root):
    b=root/TREE
    for name in CARTS:
        short=name=='m165'
        boot(root,name)
        pins=(spi.TESTS/'fire165_pins1081.sv').read_text().replace("220abc","23babc")
        pins=pins.replace("'h220000","'h23b000")
        pending=(spi.TESTS/'fire165_pending1081.sv').read_text().replace('220fe8','23bfe8')
        if not short:
            pins=pins.replace("bank(4,31)","bank(4,168)").replace("phys(ppu,31)","phys(ppu,168)")
            pins=change(pins,"'h200000+(((v>>2)&31)<<12)","(v>=232 ? 'h23a000 : 'h200000+((v>>2)<<12))")
            pending=pending.replace("'h8001,8)","'h8001,168)").replace("202fe8","22afe8")
        pending=change(pending,'nes_rom_early service(',f"nes_rom_early service(.sh_small(1'b{int(short)}),")
        pending=change(pending,'wire [21:0] mapped, request_address;',"""wire [21:0] mapped, request_address;
 reg test_address=0,hint=0;
 reg [21:0] probe;
 wire [21:0] bus_address=test_address ? probe : mapped;""")
        pending=change(pending,'.ppumem_addr(mapped)', '.ppumem_addr(bus_address)')
        pending=change(pending,".ppu_prefetch_valid(1'b0),.ppu_prefetch_address(22'd0)",
                       '.ppu_prefetch_valid(hint),.ppu_prefetch_address(probe)')
        pending=change(pending,'tick(); reset=0;',f"""tick(); reset=0;
   test_address=1;
   for(int page=0;page<64;page++)begin
     probe='h200000+page*4096+'hfff;
     for(int mode=0;mode<2;mode++)begin
       hint=mode;fetch=!hint;#1;
       if(request!==(page<{32 if short else 59}) || (request && request_address!==probe))
         $fatal(1,"bad demand/prefetch page %d mode %d",page,mode);
     end
   end
   fetch=0;hint=0;test_address=0;""")
        source=cartridge(b,short)
        spi.run('registers-'+name,b,'fire165_pins1081',source(pins),'',OUT=root)
        spi.run('pending-'+name,b,'fire165_pending1081',source(pending),'nes_rom_service',OUT=root)
    for key in SCENES:admission(root,key)
    pair=(spi.TESTS/"fire1082_planes.sv").read_text().replace("4096==32","4096==59")
    pair=pair.replace("'h3000|(lo<<6)","'h3c00|((lo&15)<<6)")
    pair=pair.replace("for (int a=0;a<=32;a++) for (int b=0;b<=32;b++)","for(int k=0;k<60;k++)submit(k,k,0);\n  for (int a=16;a<=31;a++) for (int b=0;b<60;b++)")
    pair=pair.replace("submit(32,0,1)","submit(59,59,1)").replace("submit(0,32,1)","submit(26,55,1)").replace("1089 plane","1020 plane")
    spi.run('planes',b,'fire1082_planes',pair,'nes_tile205 nes_native_arbiter165 nes_source_tile192',OUT=root)


def streams(root):
    for game,(name,_) in GAMES.items():
        short=name=='m165'
        for legacy in (False,True):
            dest=OUT/'cross' if legacy else root
            b=dest/(name if legacy else TREE)
            tb=(spi.TESTS/'fire1081_chapter.sv').read_text()
            tb=tb[:tb.index('   if(!$value$plusargs')]+"""
   fd=$fopen("pins.txt","r");if(!fd)$fatal;
   tick();reset=0;
   while($fscanf(fd,"%d %h %h",kind,address,argument)==3)begin
    case(kind)
     0:begin cpu_address=address;cpu_data=argument;writing=1;tick();writing=0;registers++;end
     1:begin ppu_address=address;ppu_end=1;tick();ppu_end=0;history++;end
     3:begin field_count++;if(field_count!=address)$fatal;end
     4:begin
      ppu_address=address;#1;
      if(physical!==22'(argument) || writable!==(argument=='h23b000))
       $fatal(1,"frame %d addr %h expected %h got %h",field_count,address,argument,physical);
      field_reads++;
     end
     default:$fatal;
    endcase
   end
   if(field_count!=7212 || !registers || !history || field_reads!=14424)$fatal;
   $display("PASS SH2 stream frames=%0d writes=%0d triggers=%0d windows=%0d",field_count,registers,history,field_reads);$finish;
 end
endmodule
"""
            if legacy and short:
                tb=tb.replace("     4:begin","     4:begin if(argument=='h23b000)argument='h220000;").replace("writable!==(argument=='h23b000)","writable!==(argument=='h220000)")
            spi.run('stream-'+game,b,'fire1081_chapter',cartridge(b,short,legacy)(tb),'',
                    OUT=dest,pins=OUT/'streams'/game/'replay.txt')


if __name__=='__main__':
    root=OUT/sys.argv[1]
    errors=[]
    for key in sys.argv[2:] or ['cold',*SCENES,'checkpoint','cross','guards','streams']:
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
            else:play(root,key)
        except Exception:
            import traceback
            traceback.print_exc()
            errors.append(key)
    if errors:raise SystemExit(str(errors))
