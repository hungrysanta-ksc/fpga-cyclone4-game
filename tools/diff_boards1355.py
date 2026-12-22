# SPDX-License-Identifier: MIT
"""Exercise the installed cart RTL side-by-side with its replacement."""
import struct
from prepare_boards1355 import OUT,TREE,SMALL,LARGE
from play_boards1355 import CARTS,GAMES,CAP
import loader_cart1102 as spi
from test_boards1311 import change


def compare(root,name):
    small=name=='vrc2a'
    old=SMALL if small else LARGE
    mask=(1<<CARTS[name][1])-1
    reference=(old/'cart_nrom.sv').read_text().replace('module cart_top(', 'module reference_cart(').replace('nes_cart1056','reference_vrc')
    tb=reference+"""
module vrc_diff;
 bit clk,ce,reset,paused,load,we,wr;
 bit [15:0] addr;
 bit [13:0] ppu;
 bit [7:0] v;
 bit [63:0] data;
 bit [9:0] wordaddr;
 bit [12:0] lane;
 wire [24:0] phys[0:1];
 wire [21:0] hint[0:1],pattern[0:1];
 wire [7:0] dq[0:1],byteout[0:1];
 wire irq[0:1],a10[0:1],allow[0:1],drive[0:1],commit[0:1];
 wire [63:0] result[0:1];
"""
    for i in (0,1):
        tb+=('reference_cart prior(' if not i else f"cart_top merged(.flags(64'd{int(small)<<14}),")
        tb+=f"""
 .prg_mask(21'd{mask}),.chr_mask(20'h1ffff),.Savestate_MAPRAMactive(paused),.ce(ce),.cpu_ce(ce),.clk(clk),
 .reset(reset),.paused(paused),.prg_ain(addr),.prg_din(v),.prg_write(wr),
 .prg_allow(allow[{i}]),.prg_aout(phys[{i}]),.chr_ain_orig(ppu),.chr_aout(pattern[{i}]),
 .prg_bus_write(drive[{i}]),.prg_dout(dq[{i}]),.prg_from_ram(8'he7),
 .mapper_data_in(8'ha5),.mapper_prg_write(commit[{i}]),.mapper_data_out(byteout[{i}]),
 .game158_preview_write(wr),.game148_hint_logic(ppu),.game148_hint_physical(hint[{i}]),
 .irq(irq[{i}]),.vram_a10(a10[{i}]),.SaveStateBus_load(load),.SaveStateBus_Adr(wordaddr),
 .SaveStateBus_wren(we),.SaveStateBus_rst(1'b0),.SaveStateBus_Din(data),
 .Savestate_MAPRAMAddr(lane),.SaveStateBus_Dout(result[{i}]));
"""
    tb+="""
 int samples;
 task automatic compare_all;
  #1;
  if((!paused && {phys[0],hint[0],pattern[0],irq[0],a10[0],allow[0],drive[0],commit[0]}!==
     {phys[1],hint[1],pattern[1],irq[1],a10[1],allow[1],drive[1],commit[1]}) ||
     (paused && result[0]!==result[1]) || (drive[0] && dq[0]!==dq[1]) || (commit[0] && byteout[0]!==byteout[1]))
    $fatal(1,"legacy mismatch addr=%h word=%0d lane=%0d sample=%0d",addr,wordaddr,lane,samples);
  samples++;
 endtask
 task automatic tick;
  compare_all();clk=1;compare_all();clk=0;
 endtask
 initial begin
  reset=1;#1;clk=1;#1;clk=0;reset=0;
  for(int n=0;n<65536;n++)begin
    addr=n;ppu=n*173;v=(n>>4)^n;ce=1;wr=1;
    wordaddr=32+((n>>3)&3);lane=n&7;
    tick();wr=0;compare_all();
  end
  for(int n=0;n<256;n++)begin
    ce=0;paused=1;we=1;load=1;
    for(int j=0;j<3;j++)begin
      wordaddr=32+j;data=64'h8172c34655a697e8*n+j;
      tick();
    end
    we=0;load=0;
    for(int j=0;j<3;j++)for(int k=0;k<8;k++)begin
      wordaddr=32+j;lane=k;compare_all();
    end
    paused=0;ce=1;
    for(int j=0;j<16;j++)begin
      addr=(n[0]?'hf000:'h6000)+j;v=n;wr=1;tick();wr=0;tick();
    end
  end
  $display("PASS old/new cart outputs, all addresses, 256 restores, samples=%0d",samples);
  $finish;
 end
endmodule
"""
    spi.run('diff-'+name,root/TREE,'vrc_diff',tb,'cart_nrom',OUT=root)


def boot(root,name,*,tree=TREE,carts=CARTS,begin=None,adapt=None):
    chip,p,c,_=carts[name]
    prg=1<<p
    size,ident,arg=prg+(1<<c),f'{chip:02x}',70 if p==17 else 66
    if begin is not None:arg=begin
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
  for(int k=0;k<256;k++)if(k!=66 && k!=67 && k!=70 && k!=71 )begin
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
   if(spi_failed!==1 || top.vrc_small!==((MODE_ARG&4)!=0))$fatal(1,"rebind");
   restart();packet('h65,0,0);if(rx[1]!==8'hd9)$fatal(1,"family");
   packet('h60,0,MODE_ARG+fast);
   if(top.vrc_small!==((MODE_ARG&4)!=0))$fatal(1,"selector");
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
   if(!fast)begin
     packet('h64,N,0);status(2,N);
     if(mem_ready!==0 || lease!==0)$fatal(1,"exit");
   end else begin
     force top.load_begin=1;
     repeat(3)@(negedge clk);
     release top.load_begin;
     repeat(16)@(negedge nes);
     if(mem_ready!==0 || top.content_lifetime.exhausted!==1)$fatal(1,"repeated load admitted");
   end
  end
  $display("PASS 1355 debug and fast boot, inverse, CRC, capture, retire, retained restart, wrong length, STOP");
  $finish;
 end
endmodule
"""
    files='nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi nes_domain_reset124 nes_source_epoch207 nes_spi_boot nes_capture_lease201'
    tb=tb.replace('SIZE_VALUE',str(size)).replace('PRG_VALUE',str(prg)).replace('MODE_ARG',str(arg))
    # Independent data for the two physical lanes, including the transposed CHR planes.
    tb=tb.replace("16'ha6a6","16'h5aa6").replace("8'ha6","((address<"+str(prg)+" ? address&1 : (address>>3)&1) ? 8'ha6 : 8'h5a)")
    if adapt is not None:tb=adapt(tb)
    spi.run('boot-'+name,root/tree,'namco1099_loader',tb,files,OUT=root)


def stream(root,game):
    """Compare CPU writes against Mesen snapshots. CPU cycles between writes
    are not replayed, so the live IRQ counter is covered by guards instead.
    """
    name,_=GAMES[game]
    e=int(name=='vrc2a')
    narrow=1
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
    assert frames==[60*i+j for i in range(1,121) for j in (0,1)]
    assert writes>0
    b=root/TREE
    tb=(spi.TESTS/'cart1118_tb.sv').read_text().split(' int a,bank0,bank1;')[0]
    tb=change(tb,'@SHORT@',str(narrow))
    tb=change(tb,'cart_top dut(',f"cart_top dut(.flags(64'd{4+(e<<14)}),.Savestate_MAPRAMactive(restore || regnum==33),")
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


def full_load(root,name):
    small=int(name=='vrc2a')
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
  .vrc_small(1'bSMALL),.load_chr32(1'b0),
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
    tb=tb.replace('ROM_BYTES',str(prg+(1<<CARTS[name][2]))).replace('PRG_BYTES',str(prg))
    tb=tb.replace('SMALL',str(small))
    spi.run('full-load-'+name,root/TREE,'full_load_tb',tb,'nes_rom_loader',OUT=root,timeout=1200)
