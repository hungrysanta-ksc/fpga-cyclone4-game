# SPDX-License-Identifier: MIT
"""CNROM/Color Dreams, cold and retained boot, capture, in-game save and restore."""
import sys,struct,shutil
from prepare_boards1343 import OUT,TREE,WIDE,OLD
from play_boards1343 import GAMES,CARTS,SCENES,CAP,rom,chip,CONFIG
from test_cart1102 import run,seed
from test_boards1311 import change
import loader_cart1102 as spi


from test_cart1115 import display
from play_boards1343 import pad,FRAMES

BUTTONS={k:(pad(k,n) if k=='shen' else (1 if n%43<6 else 0)|(128 if n>760 and n%150<85 else 0))
         for k,n in FRAMES.items()}


def scene(key):
    state=seed(key,OUT=CAP)
    assert state[41]&32 and state[40]&16
    state[20]&=~8
    meta=list(map(int,(CAP/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    page=meta[25]
    assert page<rom(key).read_bytes()[5] and meta[14]<rom(key).read_bytes()[4]//2
    word=(page<<2)|meta[14] if key=='shen' else page
    struct.pack_into('<QQQ',state,33*8,word,0,0)
    return state


def play(root,key,boot=False):
    name,crc=GAMES[key]
    cd=int(name=='cd11')
    def adapt(tb):
        tb=change(tb,'nes_probe core(',f"nes_probe core(.cd_small(1'b{cd}),.nr_config(5'd{CONFIG[key]}),")
        tb=change(tb,'nes_rom_early service(',f"nes_rom_early service(.wide_chr(1'b{int(key=='friday')}),.cd(1'b{cd}),")
        if not boot:return tb
        vector=32768-4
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
    # test_cart1102 names all logs after the game, including cold boots.
    # Keep the full checkpoint transcript when the cold probe runs last.
    folder=root
    if boot:
        folder=root/'cold'
        shutil.copytree(root/TREE,folder/TREE,dirs_exist_ok=True)
    run(key,OUT=folder,GAMES={key:(TREE,crc)},CARTS={TREE:chip(key)},seed=scene,rom=rom,
        buttons=BUTTONS[key],adapt=adapt,record_trace=True,boot_only=boot)
    if boot:
        shutil.copyfile(folder/f'{key}-vsim.log',root/f'cold-{key}-vsim.log')
    else:
        display(key,OUT=root,GAMES={key:(TREE,crc)},edition=1343)
    print('PASS',root.name,key,'boot' if boot else 'scene',flush=True)


def legacy(key):
    root=OUT/'cross'
    name,crc=GAMES[key]
    src=WIDE if name=='cn128' else OLD
    shutil.copytree(src,root/name,dirs_exist_ok=True)
    def adapt(tb):
        if name=='cn128':return tb
        tb=change(tb,'nes_rom_early service(',f"nes_rom_early service(.cd(1'b{int(name=='cd11')}),")
        return change(tb,'nes_probe core(',f"nes_probe core(.cd_small(1'b{int(name=='cd11')}),.nr_config(5'd{CONFIG[key]}),")
    run(key,OUT=root,GAMES={key:(name,crc)},CARTS={name:chip(key)},seed=scene,rom=rom,
        buttons=BUTTONS[key],adapt=adapt,record_trace=True,pins_only=True)
    print('PASS legacy',key,flush=True)


def full_load(root):
    # Keep the production write pulse widths. Verify address, chip and lane
    # independently of the readback mux over every byte of the new shape.
    tb="""`timescale 1ns/1ps
module full_load_tb;
 bit clk,reset=1,begin_load,valid,end_load;
 bit [7:0] data;
 wire [19:0] count;
 wire [21:0] address;
 wire [15:0] pins;
 wire fault,ready,loaded,ce1,ce2,we,oe,hi,lo,drive;
 nes_rom_loader dut(.mem_clk(clk),.reset(reset),.commands_blocked(1'b0),
  .cd(1'b0),.short_prg(1'b0),.bank_mask(2'b10),.load_chr32(1'b0),
  .load_begin(begin_load),.load_valid(valid),.load_end(end_load),.load_data(data),
  .start(1'b0),.stop(1'b0),.load_ready(ready),.loaded(loaded),.loaded_bytes(count),
  .fault(fault),.load_address(address),.load_pin_data(pins),.load_drive(drive),
  .load_1ce(ce1),.load_2ce(ce2),.load_we(we),.load_oe(oe),.load_bhe(hi),.load_ble(lo));
 task tick;#2.976;clk=1;#2.976;clk=0;endtask
 int cycles,strobe,p,off;
 initial begin
  repeat(4)tick();reset=0;repeat(8)tick();begin_load=1;tick();begin_load=0;
  repeat(5)tick();
  for(int i=0;i<163840;i++)begin
   if(ready!==1 || count!==i || fault)$fatal(1,"not ready %h",i);
   off=i-32768;
   p=i<32768 ? i : 'h200000+(off & ~15)+((off&7)<<1)+((off>>3)&1);
   data=i^(i>>8)^(i>>16);valid=1;tick();valid=0;
   strobe=0;cycles=0;
   while(count==i && cycles<160)begin
    if(!we)begin
     strobe++;
     if({drive,oe,ce1,ce2,hi,lo}!=={2'b11,p[1],~p[1],p[0],~p[0]} ||
        address!==(p>>2) || pins!=={data,data})$fatal(1,"pin %h",i);
    end
    tick();cycles++;
   end
   if(fault || strobe!=64 || count!==i+1)$fatal(1,"write %h %d",i,strobe);
  end
  end_load=1;tick();end_load=0;repeat(5)tick();
  if(loaded!==1 || fault || count!==163840)$fatal(1,"end");
  $display("PASS 163840 writes, address chip lane data and 64 clocks");$finish;
 end
endmodule"""
    spi.run('full-load',root/TREE,'full_load_tb',tb,'nes_rom_loader',OUT=root)


def masks(root):
    """Replay the real Friday field and inject four mask pairs plus a one-row change."""
    from plan_cart1106 import fields
    old=OUT/'cross'
    units=('nes_native_planes165 nes_native_compact181 nes_native_raster181 '
           'nes_patch_rows181 nes_patch_capture181 nes_native_frame201')
    text=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    pins=root/'friday-pins.txt'
    spi.run('replay-1343-friday',old/'cn128','replay1106',text,units,OUT=old,pins=pins)
    original=fields('friday',OUT=old,edition=1343)
    current=fields('friday',OUT=root,edition=1343)
    assert original==current and len(original[4])==224
    raw={y for y,r in enumerate(current[4]) if r>>49&1}
    assert 100 not in raw
    for mode in range(5):
        name=f'mask{mode}'
        bits=str(mode) if mode<4 else '(scanline==108 ? 1 : 0)'
        tb=change(text,"if(0 && display_mask[3])display_mask[2:1]=2'b01;",
                  "if(display_mask[3])display_mask[2:1]="+bits+";")
        spi.run('replay-1343-'+name,root/TREE,'replay1106',tb,units,OUT=root,pins=pins)
        rows=fields(name,OUT=root,edition=1343)[4]
        assert len(rows)==224
        assert {y for y,r in enumerate(rows) if r>>49&1}==raw|({100} if mode==4 else set())
        assert all((r>>37)&3==(mode&3) for r in rows if not (r>>49&1))
    print('PASS four masks, one-row override and identical original Friday field',flush=True)


def checkpoint(root,key):
    spi.checkpoint(OUT=root,CARTS={TREE:chip(key)},cart_name=TREE,scene=key)
    shutil.copyfile(root/'checkpoint-vsim.log',root/f'{key}-checkpoint-vsim.log')
    print('PASS SPI',key,flush=True)


def stream(root,game):
    import json
    board=root/TREE
    report=json.loads((OUT/'streams/report.json').read_bytes())[game]
    flags=((game=='shen')<<19) | (CONFIG[game]<<14)
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().split(' initial begin')[0]
    bus=next(l for l in (board/'rtl/nes.v').read_text().splitlines() if l.startswith('assign prg_din ='))
    tb=change(tb,'.prg_din(data)','.prg_din(prg_din)')
    tb=change(tb,' cart_top dut(',f"""
 wire prg_conflict,prg_conflict_d0;
 wire [7:0] dbus=data;
 wire [7:0] prg_din;
 bit [7:0] cpumem_din;
 {bus}
 cart_top dut(.prg_mask(21'h{(1<<chip(game)[1])-1:x}),.flags(64'd{flags}),.prg_conflict(prg_conflict),.prg_conflict_d0(prg_conflict_d0),""")
    tb+="""
 int fd,a,v,busbyte,low,high,n,frames=0,writes=0;
 initial begin
  tick();reset=0;tick();
  fd=$fopen("pins.txt","r");
  if(!fd)$fatal(1,"open");
  while(!$feof(fd))begin
   n=$fscanf(fd,"%d %d %d %d %d",a,v,busbyte,low,high);
   if(n==5)begin
    if(a!=0)begin
     cpumem_din=busbyte;
     write_reg(a,v);writes++;
    end else frames++;
    addr='h8000;ppu=0;#1;
    if(!ok || prg!==(low<<15) || chr!=='h200000+(high<<13))$fatal(1,"PRG/CHR frame %d",frames);
    addr='hffff;ppu='h1fff;#1;
    if(!ok || prg!==((low<<15)+32767) || chr!=='h201fff+(high<<13))$fatal(1,"end frame %d",frames);
   end else if(!$feof(fd))$fatal(1,"partial vector");
  end
  $display("PASS latch stream frames=%0d writes=%0d",frames,writes);$finish;
 end
endmodule"""
    units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(board/'cart_nrom.sv').read_text()+'\n'
    log=spi.run('stream-'+game,board,'cart1104_tb',units+tb,'',OUT=root,pins=OUT/'streams'/(game+'.txt'))
    assert f"PASS latch stream frames=7212 writes={report['writes']}" in log
    print('PASS stream',game,flush=True)


def boundary(root):
    """Exercise real BEGIN and STOP across the unrelated memory and NES clocks."""
    board=root/TREE
    live=(board/'nes_live_joint.sv').read_text()
    sync=live[live.index(' wire [4:0] nr_config_raw;'):live.index(' nes_probe dut(.*);')]
    common=(spi.TESTS/'namco1099_loader.sv').read_text()
    packet=common[common.index(' byte rx[8]'):common.index(' task automatic status')]
    tb="""`timescale 1ns/1ps
module boundary_tb;
 bit mem=0,clk=0,reset=1,ss=1,sck=0,mosi=0;
 always #2.976 mem=!mem;
 always #22.727 clk=!clk;
 wire miso,ready,loaded,running,failed,spi_failed,source;
 wire [19:0] count;
 wire [31:0] epoch;
 wire req;
 wire [21:0] rom_addr;
 bit [24:0] address;
 """+sync+packet+"""
 nes_spi_boot dut(.mem_clk(mem),.clk(clk),.reset(reset),.read_reset(!running),
  .source_local_reset207(!running),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.spi_miso(miso),
  .nr_config(nr_config_raw),.cd_small(cd_mem),.load_ready(ready),
  .loaded(loaded),.run_enable(running),.boot_fault(failed),.spi_fault(spi_failed),
  .source_ready204(source),.source_epoch204(epoch),.loaded_bytes(count),
  .rom_request(1'b0),.rom_address(22'b0));
 // Hold the backend idle between the address probes. Sample before the next edge.
 nes_rom_early service(.wide_chr(nr_config[4:3]==2),.cd(cd_small),.clk(clk),.reset(!source),
  .rom_ready(1'b1),.rom_response(1'b0),.rom_error(1'b0),.rom_request(req),.rom_address(rom_addr),
  .cpu_address_valid(1'b1),.cpumem_read(1'b1),.cpumem_addr(address),.cpu_sample(1'b0),
  .ppu_address_valid(1'b0),.ppumem_read(1'b0),.ppu_sample(1'b0),.ppu_prefetch_valid(1'b0));
 int n,id,arg;
 always @(posedge clk) if(source && (!running || !loaded || failed || spi_failed ||
    cd_mem!==cd_small || nr_config_raw!==nr_config ||
    count!==n))$fatal(1,"unsafe admission");
 initial begin
  address='h380000;
  for(int phase=0;phase<4;phase++)for(int m=0;m<26;m++)begin
   reset=1;repeat(8)@(negedge clk);#(phase*5+1);reset=0;
   repeat(5)@(negedge mem);
   id=m==25?'h9b:m==24?'haf:'h81;
   n=m==25?'h28000:m==24?'h40000:((m[1]?2:4)+(1<<(m>>3)))<<13;
   arg=m==25 ? 75 : m==24 ? 131 : 3 | (m[0]<<3) | (m[1]<<2) | (m[2]<<4) | (((1<<(m>>3))-1)<<5);
   packet('h60,0,arg);packet('h62,n,0);
   if(source!==0 || running!==0 || loaded!==1 || count!==n)$fatal(1,"before start");
   for(int pass=0;pass<2;pass++)begin
    packet('h63,n,0);packet('h65,0,0);
    if(rx[1]!==id[7:0] || source!==1 || epoch!==1 || cd_small!==(m==24) ||
       (nr_config!=={arg[6:4],arg[2],arg[3]}))$fatal(1,"profile %d/%d",m,phase);
    @(negedge clk);
    address=m==24?'h1ffff:'h7fff;#1;if(req!==1 || rom_addr!==address)$fatal(1,"last byte");
    address=address+1;#1;if(req!==0)$fatal(1,"overrun");
    address='h380000;#1;if(req!==0)$fatal(1,"RAM");
    packet('h64,n,pass==0);repeat(5)@(negedge clk);
    if(source!==0 || running!==0 || spi_failed || failed)$fatal(1,"STOP");
   end
   packet('h63,n,0);
   if(!spi_failed || running || source)$fatal(1,"unverified restart");
  end
  $display("PASS dual-clock geometry 104 starts 104 retained resumes 104 revoked restarts");$finish;
 end
endmodule"""
    spi.run('boundary',board,'boundary_tb',tb,
            'nes_domain_reset124 nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi '
            'nes_source_epoch207 nes_spi_boot nes_rom_service',OUT=root)
    print('PASS boundary',flush=True)


def boot(root,name,*,prg128=False):
    short=int(name=='cd11' or prg128)
    size=262144 if short else 163840 if name=='cn128' else 65536
    bus=(spi.TESTS/'namco1099_loader.sv').read_text()
    tb=bus[:bus.index(' nes_rom_spi_check')].replace("8'h92",f"8'h{CARTS[name][0]:02x}")
    tb+="""
 localparam int N='ha0000;
 wire cd_small;wire [4:0] nr_config;
 bit nes=0;
 always #23 nes=!nes;
 wire mem_ready,immutable,writing;
 wire [31:0] epoch;
 wire local_reset=reset || !running;
 nes_spi_boot top(.nr_config(nr_config),.cd_small(cd_small),.clk(nes),.mem_clk(clk),.reset(reset),.source_local_reset207(local_reset),
  .read_reset(local_reset),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.spi_miso(miso),
  .load_ready(ready),.loaded(loaded),.run_enable(running),.loaded_bytes(count),
  .boot_fault(failed),.spi_fault(spi_failed),.boot_error(error),
  .source_ready204(mem_ready),.source_rom204(immutable),.source_write204(writing),.source_epoch204(epoch),
  .rom_request(1'b0),.rom_address(22'b0),.psram_oe(oe),.psram_data(psram_data));
 wire check_fault_wire=top.check_fault;
 always @(posedge clk) if(top.check_response)begin
  if(top.check_response_address!==top.check_address ||
     top.boot.check_pins!==(top.check_address==0 ? 0 : 'h200000+(N==163840 ? 131072 : N/2)-1))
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
  restart();packet('h65,0,0);if(rx[1]!=='hd1)$fatal(1,"identity");
  packet('h60,0,'h42);if(!spi_failed || ready)$fatal(1,"legacy");
  restart();packet('h60,0,@BEGIN@);packet('h60,0,@OTHER@);
  if(!spi_failed || cd_small!==@SHORT@)$fatal(1,"changed geometry");
  for(int fast=0;fast<=1;fast++)begin
   restart();packet('h60,0,@BEGIN@+fast);
   if(cd_small!==@SHORT@)$fatal(1,"geometry");
   // Skip the middle writes, then issue the last real write and checked read.
   if(!fast)begin
    packet('h61,0,'h41);#1000;
    if(count!==1 || spi_failed || failed)$fatal(1,"first write");
    @(negedge clk);top.boot.loader.loaded_bytes=N-1;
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
   force top.loaded_bytes=N-1;
   #1;if(mem_ready!==0)$fatal(1,"partial");
   force top.loaded_bytes=20'h50000^N;
   #1;if(mem_ready!==0)$fatal(1,"opposite size");
   release top.loaded_bytes;
   repeat(16)@(negedge nes);
   if(mem_ready!==1)$fatal(1,"recovery");
   packet('h64,N,0);status(2,N);
   if(mem_ready!==0 || lease!==0)$fatal(1,"exit");
  end
  $display("PASS 1343 debug and fast boot, capture, retire, retained restart, wrong length, STOP");
  $finish;
 end
endmodule
"""
    files='nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi nes_domain_reset124 nes_source_epoch207 nes_spi_boot nes_capture_lease201'
    tb=tb.replace('@BEGIN@',str(74 if name=='cn128' else 106+24*short)).replace('@OTHER@',str(130-24*short)).replace('@SHORT@',str(short))
    tb=tb.replace("N='ha0000",f"N={size}")
    spi.run('boot-'+name,root/TREE,'namco1099_loader',tb,files,OUT=root)

def readback(root):
    # Exercise the decoupled validation port, including cancellation while queued.
    tb="""`timescale 1ns/1ps
module readback_tb;
 bit clk,reset,cd,short_prg,begin_load,end_load,check,req,stop;
 bit [1:0] mask;
 bit [19:0] addr;
 wire [19:0] response_addr,loaded_bytes;
 wire fault,ready,valid,loaded,boot_fault;
 wire [7:0] data;
 wire oe;
 tri [15:0] pins;
 assign pins=oe ? 16'hzzzz : 16'ha55a;
 nes_rom_boot top(.clk(clk),.mem_clk(clk),.reset(reset),.read_reset(1'b1),
  .cd(cd),.short_prg(short_prg),.bank_mask(mask),.load_chr32(1'b1),.load_begin(begin_load),
  .load_end(end_load),.load_valid(1'b0),.start(1'b0),.stop(stop),.loaded(loaded),
  .boot_fault(boot_fault),.loaded_bytes(loaded_bytes),.rom_request(1'b0),.rom_address('0),
  .check_enable(check),.check_request(req),.check_address(addr),
  .check_ready(ready),.check_response(valid),.check_response_address(response_addr),
  .check_fault(fault),.check_data(data),.psram_oe(oe),.psram_data(pins));
 task tick;#3;clk=1;#3;clk=0;endtask
 int prg,total,reads=0;
 task init;
  check=0;req=0;stop=0;reset=1;repeat(4)tick();reset=0;repeat(6)tick();
  begin_load=1;tick();begin_load=0;repeat(5)tick();end_load=1;tick();end_load=0;
  repeat(8)tick();
  if(loaded!==1 || loaded_bytes!==total || fault || boot_fault)$fatal(1,"load");
  check=1;repeat(8)tick();
  if(ready!==1)$fatal(1,"ready");
 endtask
 task automatic read_at(input int a);
  int chip_address,logical_address,t;
  logical_address=a<prg ? a : 'h200000+(a-prg);
  chip_address=a<prg ? a : (logical_address&~15) | ((a&7)<<1) | ((a>>3)&1);
  addr=a;req=1;tick();req=0;addr=~addr;
  if(ready!==0 || top.queued!==1)$fatal(1,"queue");
  t=0;
  while(!valid && t<64)begin tick();t++;end
  if(valid!==1 || fault || response_addr!==a || top.check_pins!==chip_address ||
     data!==(chip_address[0] ? 8'h5a : 8'ha5))$fatal(1,"readback %h %h %h",a,response_addr,top.check_pins);
  reads++;tick();if(valid || !ready)$fatal(1,"duplicate");
 endtask
 initial begin
  for(int m=0;m<8;m++)begin
   cd=m==6;short_prg=m<6 && m[0];mask=m==7 ? 2 : cd ? 0 : (1<<(m>>1))-1;
   prg=cd ? 131072 : short_prg ? 16384 : 32768;
   total=prg+(cd || m==7 ? 131072 : (mask+1)*8192);
   init();
   read_at(0);read_at(prg-1);
   for(int i=0;i<16;i++)read_at(prg+i);
   for(int i=prg+8192;i<total;i+=8192)begin read_at(i-1);read_at(i);end
   read_at(total-1);
   addr=total;req=1;tick();req=0;
   if(fault!==1 || top.queued || valid)$fatal(1,"accepted past end");
   init();addr=prg;req=1;tick();req=0;check=0;stop=1;tick();stop=0;
   repeat(36)begin tick();if(valid || !oe || top.queued)$fatal(1,"late read after STOP");end
   init();addr=0;req=1;tick();tick();req=0;
   if(fault!==1)$fatal(1,"accepted second queued read");
  end
  $display("PASS readback 8 sizes, %0d addresses, invalid end, STOP and double dispatch",reads);$finish;
 end
endmodule"""
    spi.run('readback',root/TREE,'readback_tb',tb,'nes_rom_loader nes_rom_physical nes_rom_boot',OUT=root)


def registers(root):
    board=root/TREE
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().split(' initial begin')[0]
    tb=change(tb,' cart_top dut(','''
 logic [63:0] flags;
 bit load;
 wire [63:0] saved;
 wire conflict;
 cart_top dut(.flags(flags),.prg_conflict(conflict),.SaveStateBus_Dout(saved),.Savestate_MAPRAMAddr(13'd0),''')
    tb=tb.replace("Bus_load(1'b0)","Bus_load(load)").replace("Bus_wren(1'b0)","Bus_wren(load)")
    tb=tb.replace("Bus_Adr(10'd0)","Bus_Adr(10'd32)").replace("Bus_Din(64'd0)","Bus_Din({56'd0,data})")
    tb+="""
 int mask,expected,mirror,bank;
 initial begin
  for(int m=0;m<26;m++)begin
   mask=m==25 ? 15 : (1<<(m>>3))-1;
   flags=m==25 ? (17<<14) : m==24 ? (1<<19) : (mask<<17) | ((m&7)<<14);
   reset=1;tick();reset=0;tick();
   if(saved!==0)$fatal(1,"cold");
   for(int k=0;k<256;k++)begin
    bank=m==24 ? k>>4 : k&mask;
    expected=m==24 ? (bank<<2)|(k&3) : bank;
    addr='h8000;data=k;ppu=8191;preview=1;#1;
    if(hint!=='h201fff+(bank<<13))$fatal(1,"prediction");
    preview=0;write_reg('h8000,k);
    if(saved!==expected || conflict!==(m==24 || !(m&4)))$fatal(1,"write or conflict %d",m);
    write_reg('h7fff,0);
    if(saved!==expected)$fatal(1,"low write");
    write_reg('hffff,0);
    load=1;data=expected;tick();load=0;tick();
    if(saved!==expected)$fatal(1,"load");
    for(int q=0;q<4;q++)begin
     addr='h8000+q*8192+8191;ppu='h2000+q*1024;#1;
     mirror=m==24 || (m&1) ? q : q>>1;
     if(!ok || prg!==(m==24?((k&3)<<15)+(addr&32767):(addr&((m&2)?16383:32767)))
        || a10!==mirror[0] || chr!=='h3a0000+mirror[0]*1024)$fatal(1,"PRG or CIRAM %d %d %d",m,k,q);
     ppu=q*2048+2047;#1;if(ca || chr!=='h200000+(bank<<13)+ppu || hint!==chr)$fatal(1,"CHR ROM");
    end
   end
  end
  $display("PASS 26 modes 6656 latch byte writes and restores");$finish;
 end
endmodule"""
    units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(board/'cart_nrom.sv').read_text()+'\n'
    spi.run('registers',board,'cart1104_tb',units+tb,'',OUT=root)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    errors=[]
    for key in sys.argv[2:] or ['boot',*SCENES,'checkpoint','boundary','registers','streams','cold',
                               'cross-friday','readback','masks']:
        try:
            if key=='cold':
                for k in SCENES:play(root,k,True)
            elif key=='checkpoint':
                for k in SCENES:checkpoint(root,k)
            elif key=='registers':registers(root)
            elif key=='readback':readback(root)
            elif key=='masks':
                masks(root)
                full_load(root)
            elif key=='full-load':full_load(root)
            elif key.startswith('cross-'):legacy(key[6:])
            elif key=='boundary':boundary(root)
            elif key=='boot':
                for k in CARTS:boot(root,k)
            elif key=='streams':
                for k in GAMES:stream(root,k)
            else:play(root,key)
        except Exception:
            import traceback
            traceback.print_exc()
            errors.append(key)
    if errors:raise SystemExit(str(errors))
