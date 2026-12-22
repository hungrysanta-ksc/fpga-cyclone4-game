# SPDX-License-Identifier: MIT
"""Run via the Starter FLOAT wrapper."""
import shutil,sys
from play_boards1349 import OUT,SMALL,LARGE,ORIG,short,SCENES,SAVE,CARTS,GAMES,rom,pad
from prepare_boards1349 import TREE
from functools import partial
from unittest.mock import patch
import struct
import test_cart1148 as old
import loader_cart1102 as spi
from test_boards1311 import change,display,run
from plan_cart1106 import fields


def preflight(root):
    screen=root/'screen'
    screen.mkdir(exist_ok=True)
    for key,game in SCENES.items():
        path=ORIG[game].OUT/'trial01'
        old=1325 if game in short.GAMES else 1332
        shutil.copyfile(path/(key+'-pins.txt'),screen/(key+'-pins.txt'))
        display(key,OUT=screen,GAMES={key:(SMALL,GAMES[game][1])},edition=1349)
        same=fields(key,OUT=path,edition=old)==fields(key,OUT=screen,edition=1349)
        assert same,key
        print('screen',key,'identical',same,flush=True)


def config(tb,name):
    e=int(name in ('v23l','v23s'))
    short=int(name in ('vrc4b','v23s'))
    tb=change(tb,'nes_probe core(',f"nes_probe core(.vrc_narrow(1'b{short}),.vrc_small(1'b{e}),")
    return change(tb,'nes_rom_early service(',f"nes_rom_early service(.vrc_narrow(1'b{short}),")


def play(root,key):
    game=SCENES[key]
    name,crc=GAMES[game]
    CAP=ORIG[game].CAP
    tree=TREE
    chip={tree:CARTS[name]}
    games={key:(tree,crc)}
    full=key==game+str(SAVE[game])
    frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
    def adapt(tb):
        return config(tb,name)
    seed=partial(old.scene,OUT=CAP,GAMES=GAMES,CARTS=CARTS)
    run(key,OUT=root,GAMES=games,CARTS=chip,seed=seed,rom=lambda _:rom(game),
        adapt=adapt,record_trace=True,pins_only=not full,buttons=pad(game,frame))
    if full:
        spi.checkpoint(OUT=root,CARTS=chip,cart_name=TREE,scene=key)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(key+'-'+f.name))
    display(key,OUT=root,GAMES=games,edition=1349)
    print('PASS',key,flush=True)


def cold(root,key):
    name,crc=GAMES[key]
    def adapt(tb):
        tb=config(tb,name)
        # Use the normal cold release, never request a checkpoint load.
        start=tb.index(' $readmemh("slot.hex",checkpoint);')
        return tb[:start]+"""
 repeat(8)@(negedge clk);reset=0;
 wait(init_done);repeat(4)@(negedge clk);boot_hold=0;tracking=1;
 wait(complete);
 if(cpu_reads<64 || loads || restored)$fatal(1,"invalid reset capture");
 $display("PASS pin capture PRG=%0d CHR=%0d",cpu_reads,chr_reads);$finish;
end
initial begin repeat(1200000)@(posedge clk);$fatal(1,"no first raster");end
endmodule"""
    run(key,OUT=root,GAMES={key:(TREE,crc)},CARTS={TREE:CARTS[name]},seed=lambda _:bytes(21264),
        rom=rom,adapt=adapt,record_trace=True,pins_only=True,buttons=0)
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    # A disabled display can occupy all 224 rows during startup.
    tb=change(tb,'|| !normal ||','|| normal+blanks+raw!=224 ||')
    spi.run('replay-1349-'+key,root/TREE,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=root,pins=root/(key+'-pins.txt'))
    print('PASS cold',key,flush=True)


def stream(root,game):
    """Compare CPU writes against Mesen snapshots. CPU cycles between writes
    are not replayed, so the live IRQ counter is covered by guards instead.
    """
    name,_=GAMES[game]
    CAP=ORIG[game].CAP
    e=int(name in ('v23l','v23s'))
    narrow=int(name in ('v23s','vrc4b'))
    records=(CAP/(game+'.states')).read_text().split('FRAME ')[1:]
    events=iter(struct.iter_unpack('<HHB',(CAP/(game+'.ports')).read_bytes()))
    current=next(events)
    path=root/(game+'-ports.txt')
    frames=[]
    writes=0
    with path.open('w') as fp:
        def emit(a,v):
            nonlocal writes
            if a>=0x8000:
                fp.write(f'{a:x} {v:x}\n')
                writes+=1
        for record in records:
            lines=record.splitlines()
            frame=int(lines[0])
            frames.append(frame)
            state=dict(s.split('=',1) for s in lines[1:])
            while current[0]<frame:
                emit(*current[1:])
                current=next(events,(65536,0,0))
            def get(k):
                v=state['mapper.'+k]
                return int(v=='true') if v in ('true','false') else int(v)
            ctrl=get('prgReg0')|(get('prgReg1')<<5)|(get('prgMode')<<10)
            ctrl|=get('irq.irqReloadValue')<<13
            for i,field in enumerate(('Enabled','EnabledAfterAck','CycleMode')):
                ctrl|=get('irq.irq'+field)<<(38+i)
            banks=0
            for i in range(8):
                offset=get('chrMemoryOffset'+str(i*4))
                assert 0<=offset<(262144>>narrow) and not offset%1024
                banks|=(offset>>10)<<(8*i)
            fp.write(f'{frame:x} {ctrl:x} {banks:x}\n')
        if current[0]<65536:emit(*current[1:])
        for t,a,v in events:emit(a,v)
    assert frames==[60*i+j for i in range(1,121) for j in (0,1) if not (game=='paro' and i==44)]
    assert writes>0
    b=root/TREE
    tb=(spi.TESTS/'cart1118_tb.sv').read_text().split(' int a,bank0,bank1;')[0]
    tb=change(tb,'@SHORT@',str(narrow))
    tb=change(tb,'cart_top dut(',f"cart_top dut(.flags(64'd{4+(e<<14)+(narrow<<15)}),.Savestate_MAPRAMactive(restore || regnum==33),")
    tb+="""
 int fd,n,port,rows=0,writes=0;
 reg [63:0] value,banks;
 initial begin
  tick();reset=0;tick();
  fd=$fopen("pins.txt","r");if(!fd)$fatal(1,"open");
  while(!$feof(fd))begin
   n=$fscanf(fd,"%h %h",port,value);
   if(n==2)begin
    if(port>=32768)begin put(port,value[7:0]);writes++;end
    else begin
     if($fscanf(fd,"%h",banks)!=1)$fatal(1,"missing CHR vector");
     capture_control();
     if({saved_ctrl[40:38],saved_ctrl[20:13],saved_ctrl[10:0]}!==
        {value[40:38],value[20:13],value[10:0]})$fatal(1,"PRG/IRQ frame %d",port);
     for(int i=0;i<8;i++)begin
      ppu=i<<10;#1;
      if(chr!==('h200000+(banks[8*i+:8]<<10)))$fatal(1,"CHR frame %d bank %d",port,i);
     end
     rows++;
    end
   end else if(!$feof(fd))$fatal(1,"malformed stream");
  end
  $display("PASS VRC stream writes=%0d snapshots=%0d",writes,rows);$finish;
 end
endmodule
"""
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    log=spi.run('stream-'+game,b,'cart1118_tb',units+tb,'',OUT=root,pins=path)
    assert f'PASS VRC stream writes={writes} snapshots={len(frames)}' in log
    print('PASS stream',game,writes,len(frames),flush=True)


def registers(root):
    simulate=spi.run
    for name,(e,narrow,a0,a1) in {'v23s':(1,1,4,8),'vrc4b':(0,1,2,1),
                                 'v23l':(1,0,4,8),'vrc4d':(0,0,8,4)}.items():
        def regs(n,b,top,tb,units,**kw):
            tb=change(tb,'cart_top dut(',f"cart_top dut(.flags(64'd{4+(e<<14)+(narrow<<15)}),")
            simulate('registers-'+name,b,top,tb,units,**kw)
        with patch.object(spi,'run',regs):
            old.registers(TREE,OUT=root,short=bool(narrow),a0=a0,a1=a1)
        print('PASS registers',name,flush=True)


def edge(root):
    files='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    def check(n,board,body):
        return spi.run(n,board,'replay1106',body,files,OUT=root,pins=root/'gradius18-pins.txt')
    assert 'valid=0 errors=0000000 patcherr=08' in check('prior-gradius18',LARGE,tb)
    guard=change(tb,'dot=x;color=rgb;', "dot=x;color=rgb ^ ((y==222 && x==9)?6'd1:6'd0);")
    after=check('edge-gradius18',root/TREE,guard)
    assert 'PATCH y=214 mask=0e' in after and 'valid=1 errors=0000000 patcherr=00' in after
    print('PASS edge',flush=True)


def boot(root,name):
    size,ident,arg={'v23s':(0x40000,'b1',78),'vrc4b':(0x40000,'b3',74),
                    'v23l':(0x80000,'b2',70),'vrc4d':(0x80000,'a2',66),'vrc7b':(0x80000,'b4',82)}[name]
    prg=size//2
    bus=(spi.TESTS/'namco1099_loader.sv').read_text()
    tb=bus[:bus.index(' nes_rom_spi_check')].replace("8'h92","8'h"+ident).replace('[20:0]', '[19:0]')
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
    packets=bus[bus.index(' byte rx'):bus.index(' int prg,n,seen;')]
    packets=change(packets,'b[5]=~arg;', 'b[5]=~arg ^ (corrupt==1);')
    packets=change(packets,'b[6]=crc;', 'b[6]=crc ^ (corrupt==2);')
    tb+=' int corrupt=0;\n'+change(packets,'|| check_fault','|| check_fault_wire')
    tb+="""
 localparam int N=SIZE_VALUE,P=PRG_VALUE;
 always @(posedge clk)if(!reset && top.check_response)begin
   int a,c,expected;
   a=top.check_address;
   c=a-P;
   expected=a<P ? a : 'h200000+ (c & ~15)+((c & 7)<<1)+((c>>3)&1);
   if(top.boot.check_pins!==expected[21:0] || top.check_response_address!==a[21:0])
     $fatal(1,"read mapping %h %h %h",a,top.boot.check_pins,expected);
 end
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
  for(int k=0;k<256;k++)if(k!=66 && k!=67 && k!=70 && k!=71 && k!=74 && k!=75 && k!=78 && k!=79)begin
    restart();packet('h60,0,k);
    if(spi_failed!==1 || running || top.control.vrc_bound)$fatal(1,"bad BEGIN %h",k);
  end
  for(int fast=0;fast<=1;fast++)begin
   for(corrupt=1;corrupt<=2;corrupt++)begin
    restart();packet('h60,0,MODE_ARG+fast);
    if(spi_failed!==1 || running || top.control.vrc_bound)$fatal(1,"invalid header %d",corrupt);
   end
   corrupt=0;
   restart();packet('h60,0,MODE_ARG+fast);packet('h60,0,(MODE_ARG^4)+fast);
   if(spi_failed!==1 || top.vrc_small!==((MODE_ARG&4)!=0) || top.vrc_narrow!==(N=='h40000))$fatal(1,"rebind");
   restart();packet('h65,0,0);if(rx[1]!==8'hd6)$fatal(1,"family");
   packet('h60,0,MODE_ARG+fast);
   if(top.vrc_small!==((MODE_ARG&4)!=0) || top.vrc_narrow!==(N=='h40000))$fatal(1,"selector");
   // Skip the middle writes, then issue the last real write and checked read.
   if(!fast)begin
    @(negedge clk);top.boot.loader.loaded_bytes=N-1;
    packet('h61,N-1,'h5a);#1000;
   end
   packet('h62,N,0);
   if(!fast)begin
    status(2,N);packet('h66,0,0);readback(0);readback(1);
    for(int a=P-2;a<=P+16;a++)begin
     @(negedge clk);top.control.check_next=a;readback(a);
    end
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
   force top.loaded_bytes=N-1;
   #1;if(mem_ready!==0)$fatal(1,"partial");
   release top.loaded_bytes;
   repeat(16)@(negedge nes);
   if(mem_ready!==1'b1)$fatal(1,"recovery");
   packet('h64,N,0);status(2,N);
   if(mem_ready!==0 || lease!==0)$fatal(1,"exit");
  end
  $display("PASS 1349 debug and fast boot, inverse, CRC, capture, retire, retained restart, wrong length, STOP");
  $finish;
 end
endmodule
"""
    files='nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi nes_domain_reset124 nes_source_epoch207 nes_spi_boot nes_capture_lease201'
    tb=tb.replace('SIZE_VALUE',str(size)).replace('PRG_VALUE',str(prg)).replace('MODE_ARG',str(arg))
    # Independent data for the two physical lanes, including the transposed CHR planes.
    tb=tb.replace("16'ha6a6","16'h5aa6").replace("8'ha6","((address<"+str(prg)+" ? address&1 : (address>>3)&1) ? 8'ha6 : 8'h5a)")
    spi.run('boot-'+name,root/TREE,'namco1099_loader',tb,files,OUT=root)


def full_load(root,name):
    small=int(name=='v23s')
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
  .vrc_narrow(1'bSMALL),.load_chr32(1'b0),
  .load_begin(begin_load),.load_valid(valid),.load_end(end_load),.load_data(data),
  .start(1'b0),.stop(1'b0),.load_ready(ready),.loaded(loaded),.loaded_bytes(count),
  .fault(fault),.load_address(address),.load_pin_data(pins),.load_drive(drive),
  .load_1ce(ce1),.load_2ce(ce2),.load_we(we),.load_oe(oe),.load_bhe(hi),.load_ble(lo));
 task tick;#2.976;clk=1;#2.976;clk=0;endtask
 int cycles,strobe,p,off;
 initial begin
  repeat(4)tick();reset=0;repeat(8)tick();begin_load=1;tick();begin_load=0;
  repeat(5)tick();
  for(int i=0;i<ROM_BYTES;i++)begin
   if(ready!==1 || count!==i || fault)$fatal(1,"not ready %h",i);
   off=i-PRG_BYTES;
   p=i<PRG_BYTES ? i : 'h200000+(off & ~15)+((off&7)<<1)+((off>>3)&1);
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
  if(loaded!==1 || fault || count!==ROM_BYTES)$fatal(1,"end");
  $display("PASS ROM_BYTES writes, address chip lane data and 64 clocks");$finish;
 end
endmodule"""
    prg=1<<CARTS[name][1]
    tb=tb.replace('ROM_BYTES',str(prg*2)).replace('PRG_BYTES',str(prg))
    tb=tb.replace('SMALL',str(small))
    spi.run('full-load-'+name,root/TREE,'full_load_tb',tb,'nes_rom_loader',OUT=root,timeout=1200)


def addresses(root):
    # Drive the combinational address cones only. BEGIN, pin timing and STOP
    # are exercised separately in the loader and boundary benches.
    tb="""module addresses;
 bit small_rom;
 bit [19:0] offset;
 bit [21:0] expected,pins;
 wire [19:0] response;
 nes_rom_boot dut(.vrc_narrow(small_rom),.check_address(offset),.check_response_address(response));
 initial begin
  force dut.loader.loaded_bytes=offset;
  force dut.check_pins=pins;
  for(int bits=17;bits<=18;bits++)begin
   small_rom=bits==17;
   for(int i=0;i<(2<<bits);i++)begin
    offset=i;
    expected=i<(1<<bits) ? i : 'h200000+i-(1<<bits);
    pins=expected[21] ? {expected[21:4],expected[2:0],expected[3]} : expected;
    #1;
    if(dut.address_valid!==1 || dut.physical_check_address!==expected ||
       dut.loader.byte_address!==expected || response!==offset ||
       (small_rom && dut.loader.byte_address[17]!==0))$fatal(1,"layout %d %h",bits,i);
   end
   offset=2<<bits;#1;if(dut.address_valid!==0)$fatal(1,"overrun");
  end
  $display("PASS 786432 loader and independent readback offsets");$finish;
 end
endmodule"""
    spi.run('addresses',root/TREE,'addresses',tb,
            'nes_domain_reset124 nes_rom_loader nes_rom_physical nes_rom_boot',OUT=root)


def boundary(root):
    """Exercise real BEGIN and STOP across the unrelated memory and NES clocks."""
    board=root/TREE
    live=(board/'nes_live_joint.sv').read_text()
    sync=live[live.index(' wire seven_mem,' if ' wire seven_mem,' in live else ' wire vrc_mem,width_mem;'):live.index(' nes_probe dut(.*);')]
    common=(spi.TESTS/'namco1099_loader.sv').read_text()
    packet=common[common.index(' byte rx[8]'):common.index(' task automatic status')]
    tb="""`timescale 1ns/1ps
module boundary_tb;
 bit mem=0,clk=0,reset=1,ss=1,sck=0,mosi=0;
 always #2.976 mem=!mem;
 always #22.718 clk=!clk;
 wire miso,ready,loaded,running,failed,spi_failed,source;
 wire [19:0] count;
 wire [31:0] epoch;
 wire req;
 wire [21:0] rom_addr;
 bit [24:0] address;
 bit [21:0] pattern_addr;
 bit pattern,advance;
 """+sync+packet+"""
 nes_spi_boot dut(.mem_clk(mem),.clk(clk),.reset(reset),.read_reset(!running),
  .source_local_reset207(!running),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.spi_miso(miso),
  .vrc_small(vrc_mem),.vrc_narrow(width_mem),.load_ready(ready),
  .loaded(loaded),.run_enable(running),.boot_fault(failed),.spi_fault(spi_failed),
  .source_ready204(source),.source_epoch204(epoch),.loaded_bytes(count),
  .rom_request(1'b0),.rom_address(22'b0));
 // Hold the backend idle between the address probes. Sample before the next edge.
 nes_rom_early service(.vrc_narrow(vrc_narrow),.clk(clk),.reset(!source),
  .rom_ready(1'b1),.rom_response(1'b0),.rom_error(1'b0),.rom_request(req),.rom_address(rom_addr),
  .cpu_address_valid(1'b1),.cpumem_read(1'b1),.cpumem_addr(address),.cpu_sample(1'b0),
  .ppu_address_valid(pattern),.ppumem_read(pattern),.ppumem_addr(pattern_addr),
  .ppu_sample(1'b0),.ppu_prefetch_valid(advance),.ppu_prefetch_address(pattern_addr));
 always @(posedge clk) if(source && (!running || !loaded || failed || spi_failed ||
    width_mem!==vrc_narrow || vrc_mem!==vrc_small ||
    count!==(vrc_narrow ? 20'h40000 : 20'h80000)))$fatal(1,"unsafe admission");
 int n,id,arg,limit;
 initial begin
  address='h380000;
  for(int phase=0;phase<9;phase++)for(int m=0;m<4;m++)begin
   reset=1;repeat(8)@(negedge clk);#(phase*5+1);reset=0;
   repeat(5)@(negedge mem);
   id=m==3 ? 'hb1 : m==2 ? 'hb3 : m==1 ? 'hb2 : 'ha2;
   n=m[1] ? 'h40000 : 'h80000;
   limit=m[1] ? 'h220000 : 'h240000;
   arg=67 | (m<<2);
   packet('h60,0,arg);packet('h62,n,0);
   if(source!==0 || running!==0 || loaded!==1 || count!==n)$fatal(1,"before start");
   for(int pass=0;pass<2;pass++)begin
    packet('h63,n,0);packet('h65,0,0);
    if(rx[1]!==id[7:0] || source!==1 || epoch!==1 || vrc_small!==m[0] || vrc_narrow!==m[1])$fatal(1,"profile %d/%d",m,phase);
    @(negedge clk);
    address=(n/2)-1;#1;if(req!==1 || rom_addr!==(n/2)-1)$fatal(1,"PRG");
    address=(n/2);#1;if(req!==0)$fatal(1,"PRG overrun");
    address='h380000;#1;if(req!==0)$fatal(1,"RAM");
    for(int k=0;k<2;k++)begin
     pattern=!k;advance=k;
     pattern_addr=limit-1;#1;if(req!==1 || rom_addr!==limit-9)$fatal(1,"CHR plane");
     pattern_addr=limit;#1;if(req!==0)$fatal(1,"CHR overrun");
     pattern_addr='h220000;#1;if(req!==!m[1])$fatal(1,"CHR bit 17");
     pattern=0;advance=0;
    end
    packet('h64,n,pass==0);repeat(5)@(negedge clk);
    if(source!==0 || running!==0 || spi_failed || failed)$fatal(1,"STOP");
   end
   packet('h63,n,0);
   if(!spi_failed || running || source)$fatal(1,"unverified restart");
  end
  $display("PASS dual-clock geometry 36 starts 36 retained resumes 36 revoked restarts");$finish;
 end
endmodule"""
    spi.run('boundary',board,'boundary_tb',tb,
            'nes_domain_reset124 nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi '
            'nes_source_epoch207 nes_spi_boot nes_rom_service',OUT=root)
    print('PASS boundary',flush=True)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    failures=[]
    for key in sys.argv[2:] or ['screen','registers','streams',*SCENES,'edge','cold','addresses','boundary','boot','writes']:
        try:
            if key=='screen':preflight(root)
            elif key=='registers':registers(root)
            elif key=='boot':
                for name in CARTS:boot(root,name)
            elif key=='boundary':boundary(root)
            elif key=='addresses':addresses(root)
            elif key=='writes':
                for name in ('v23s','v23l'):
                    full_load(root,name)
                    print('PASS writes',name,flush=True)
            elif key=='edge':edge(root)
            elif key=='cold':
                for game in GAMES:cold(root,game)
            elif key=='streams':
                for game in GAMES:stream(root,game)
            else:play(root,key)
        except Exception:
            import traceback
            traceback.print_exc()
            failures.append(key)
    if failures:raise SystemExit(str(failures))
