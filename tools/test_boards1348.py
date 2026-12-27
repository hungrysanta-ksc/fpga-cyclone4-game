# SPDX-License-Identifier: MIT
"""Check three mixed CHR geometries against their original boards."""
import shutil
import sys
from prepare_boards1348 import OUT,TREE
from play_boards1348 import GAMES,CARTS,rom,ORIGINAL,scene
from test_boards1311 import change
from test_cart1102 import run
import traceback
import loader_cart1102 as spi
from unittest.mock import patch
import test_cart1117 as mixed


def config(tb,name,legacy=False):
    if name=='192':
        tb=tb.replace("pa[21:12]==10'h200","pa[21:12]==10'h202")
        if legacy:tb=change(tb,"reader(.mx_small(1'b0),","reader(")
    if legacy:return tb
    for cell in ('nes_rom_early service(', 'nes_probe core(', ' mem(.clk(clk),'):
        tb=change(tb,cell,cell+f".mx_192(1'b{int(name=='192')}),")
    return tb


def cold(root,key):
    name,crc=GAMES[key]
    tree=TREE
    def adapt(tb):
        tb=config(tb,name)
        # Use the normal cold release, never request a checkpoint load.
        tb=change(tb,'reg tracking=0;',f"""reg tracking=0;
 bit vec_lo,vec_hi;
 always @(posedge clk) if(tracking && core.rom_cpu_sample) begin
  if(ca=={(1<<CARTS[name][1])-4}) vec_lo<=1;
  if(ca=={(1<<CARTS[name][1])-3} && vec_lo) vec_hi<=1;
 end""")
        start=tb.index(' $readmemh("slot.hex",checkpoint);')
        return tb[:start]+"""
 repeat(8)@(negedge clk);reset=0;
 wait(init_done);repeat(4)@(negedge clk);boot_hold=0;tracking=1;
 wait(cpu_reads>=256);
 if(!vec_hi || loads || restored)$fatal(1,"invalid reset capture");
 $display("PASS reset vector and 256 ROM reads");$finish;
end
initial begin repeat(150000)@(posedge clk);$fatal(1,"no ROM reads");end
endmodule"""
    run(key,OUT=root,GAMES={key:(tree,crc)},CARTS={tree:CARTS[name]},seed=lambda _:bytes(17168),
        rom=rom,adapt=adapt,boot_only=True,buttons=0)
    shutil.copyfile(root/(key+'-vsim.log'),root/('cold-'+key+'-vsim.log'))
    print('PASS cold',key,flush=True)


def play(root,key,control=False):
    name,crc=GAMES[key]
    carts={TREE:CARTS[name]}
    games={key:(TREE,crc)}
    if control:
        root=root/'legacy'/name
        if not (root/TREE).exists():shutil.copytree(ORIGINAL[key],root/TREE)
    run(key,OUT=root,GAMES=games,CARTS=carts,seed=scene,rom=rom,
        adapt=lambda tb:config(tb,name,control),record_trace=True,pins_only=control)
    if not control:
        spi.checkpoint(OUT=root,CARTS=carts,cart_name=TREE,scene=key,words=2146)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(key+'-'+f.name))
    with patch.object(mixed,'OUT',root),patch.object(mixed,'GAMES',games):
        mixed.display(key)
    shutil.copyfile(root/f'replay-1117-{key}-vsim.log',root/f'replay-1348-{key}-vsim.log')
    print('PASS',root.name,key,flush=True)


def boot(root,name,*,extra=False):
    small=name=='mx195s'
    size,prg,ident,arg=(0xa0000,0x80000,'a0',70) if small else (0xc0000,0x80000,'9f',66)
    if name=='192':ident,arg='88',74
    if extra and name=='dds':size,prg,arg=0x80000,0x40000,82
    if extra and name=='metalv':ident,arg='88',90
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
    tb+=bus[bus.index(' byte rx'):bus.index(' int prg,n,seen;')].replace('|| check_fault','|| check_fault_wire')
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
  for(int k=0;k<256;k++)if(k!=66 && k!=67 && k!=70 && k!=71 && k!=74 && k!=75)begin
    restart();packet('h60,0,k);
    if(!spi_failed || running || top.control.mx_bound)$fatal(1,"bad BEGIN %h",k);
  end
  for(int fast=0;fast<=1;fast++)begin
   restart();packet('h60,0,MODE_ARG+fast);packet('h60,0,(MODE_ARG==66 ? 70 : 66)+fast);
   if(!spi_failed || top.mx_small!==(N=='ha0000))$fatal(1,"rebind");
   restart();packet('h65,0,0);if(rx[1]!==8'hd5)$fatal(1,"family");
   packet('h60,0,MODE_ARG+fast);
   if(top.mx_192!==(MODE_ARG==74) || top.mx_small!==(N=='ha0000))$fatal(1,"selector");
   // Skip the middle writes, then issue the last real write and checked read.
   if(!fast)begin
    @(negedge clk);top.boot.loader.loaded_bytes=N-1;top.boot.loader.low_full=1;
    packet('h61,N-1,'h5a);#1000;
   end
   packet('h62,N,0);
   if(!fast)begin
    status(2,N);packet('h66,0,0);readback(0);readback(1);
    for(int a=P+'h1fffe;a<=P+'h20001 && a<N;a++)begin
     @(negedge clk);top.control.check_next=a;readback(a);
    end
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
   force top.loaded_bytes=N-1;top.boot.loader.low_full=1;
   #1;if(mem_ready!==0)$fatal(1,"partial");
   release top.loaded_bytes;
   repeat(16)@(negedge nes);
   if(mem_ready!==1'b1)$fatal(1,"recovery");
   packet('h64,N,0);status(2,N);
   if(mem_ready!==0 || lease!==0)$fatal(1,"exit");
  end
  $display("PASS 1348 debug and fast boot, capture, retire, retained restart, wrong length, STOP");
  $finish;
 end
endmodule
"""
    files='nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi nes_domain_reset124 nes_source_epoch207 nes_spi_boot nes_capture_lease201'
    if extra:
        tb=tb.replace('k!=75)', 'k!=75 && k!=82 && k!=83 && k!=90 && k!=91)')
        tb=tb.replace('top.mx_192!==(MODE_ARG==74)', '''top.mx_192!==(MODE_ARG==74 || MODE_ARG==90) ||
      top.mx_v!==(MODE_ARG==90) || top.mx_short!==(MODE_ARG==82)''')
    tb=tb.replace('SIZE_VALUE',str(size)).replace('PRG_VALUE',str(prg)).replace('MODE_ARG',str(arg))
    # Independent data for the two physical lanes, including the transposed CHR planes.
    tb=tb.replace("16'ha6a6","16'h5aa6").replace("8'ha6","((address<"+str(prg)+" ? address&1 : (address>>3)&1) ? 8'ha6 : 8'h5a)")
    spi.run('boot-'+name,root/TREE,'namco1099_loader',tb,files,OUT=root)


def full_load(root,name):
    small=int(name=="mx195s")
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
  .mx_small(1'bSMALL),.load_chr32(1'b0),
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
    tb=tb.replace('163840',str(655360 if small else 786432)).replace('32768',str(524288))
    tb=tb.replace('SMALL',str(small))
    spi.run('full-load-'+name,root/TREE,'full_load_tb',tb,'nes_rom_loader',OUT=root,timeout=1200)


def registers(root,name):
    mode=192 if name=='192' else 195
    board=root/TREE
    tb=(spi.TESTS/'cart1105_tb.sv').read_text().replace('@P@','19').replace('@C@','18')
    tb=change(tb,'cart_top dut(',f"cart_top dut(.flags(64'd{mode}),")
    tb=change(tb,"    if(chr!==",f"""    if(ca!==((i>>2)=={2 if mode==192 else 0}))$fatal(1,"RAM select %d",i);
    if(chr!==""")
    tb=change(tb,"   wr=0;write_reg('ha001", """   for(int k=0;k<4096;k++)begin
    addr='h5000+k;wr=1;#1;if(ok!==0)$fatal(1,"5000 write");
    wr=0;#1;if(ok!==0)$fatal(1,"5000 read");
   end
   wr=0;write_reg('ha001""")
    units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(board/'cart_nrom.sv').read_text()+'\n'
    spi.run('registers-'+name,board,'cart1105_tb',units+tb,'',OUT=root)
    irq=(spi.TESTS/'mixed_irq1068_tb.sv').read_text()
    if '.flags(' not in irq:irq=irq.replace('cart_top cart(',f"cart_top cart(.flags(64'd{mode}),")
    spi.run('irq-'+name,board,'mixed_irq1068_tb',units+irq,'',OUT=root)


def mixed_path(root,name):
    mode=192 if name=='192' else 195
    for kind in ('snapshot','tile'):
        top='mixed_'+kind+'1067_tb'
        tb=(spi.TESTS/(top+'.sv')).read_text().replace('MAPPER=191',f'MAPPER={mode}')
        if mode==195:tb=tb.replace(" : 'h2000;"," : 'h0;")
        tb=change(tb,'.BASE(BASE)',".BASE(18'd0)")
        unit='snap' if kind=='tile' else 'dut'
        tb=change(tb,') '+unit+'(',') '+unit+'(.mx_192(MAPPER==192),')
        if kind=='tile':
            tb=tb.replace(' tile(.clk',' tile(.mx_192(MAPPER==192),.clk')
            if mode==195:
                tb=tb.replace("plan_tag(14'd1)","plan_tag(14'd256)").replace('chr[24+count/2]','chr[4104+count/2]')
            tb=tb.replace('$readmemh("chr.hex",chr);',"for(int i=0;i<LEN;i++)chr[i]=8'hbd^i;")
        else:
            tb=change(tb,"get(BASE,2,0,1);","get(BASE,2,0,1);get(BASE^'h2000,1,0,1);")
        spi.run(kind+'-'+name,root/TREE,top,'`define TEST_M9K\n`define TEST_SHARED_OWNER\n'+tb,
                'nes_tile205 nes_chr_snapshot nes_native_arbiter165 nes_source_tile192',OUT=root)


def physical(root,name):
    # Retain the 1317 real-reader test for both sizes. BEGIN 74 now
    # selects mapper 192, so use the reserved 192+small combination.
    import test_boards1317 as sizes
    from test_boards1311 import geometry_cases
    def family(tb,small,**kw):
        tb=geometry_cases(tb,small,prefix='mx',family='d5')
        return tb.replace("packet('h60,0,74);","packet('h60,0,78);")
    with patch.object(sizes,'geometry_cases',family):
        sizes.io(root,name)


def addresses(root):
    # Drive the combinational address cones only. BEGIN, pin timing and STOP
    # are exercised separately in the loader and boundary benches.
    tb="""module addresses;
 bit small_rom;
 bit [19:0] offset;
 bit [21:0] expected,pins;
 wire [19:0] response;
 nes_rom_boot dut(.mx_small(small_rom),.check_address(offset),.check_response_address(response));
 initial begin
  force dut.loader.loaded_bytes=offset;
  force dut.check_pins=pins;
  for(int bits=0;bits<2;bits++)begin
   small_rom=bits==0;
   for(int i=0;i<(small_rom?'ha0000:'hc0000);i++)begin
    offset=i;
    expected=i<'h80000 ? i : 'h200000+i-'h80000;
    pins=expected[21] ? {expected[21:4],expected[2:0],expected[3]} : expected;
    #1;
    if(dut.address_valid!==1 || dut.physical_check_address!==expected ||
       dut.loader.byte_address!==expected || response!==offset)$fatal(1,"layout %d %h",bits,i);
   end
   offset=small_rom?'ha0000:'hc0000;#1;if(dut.address_valid!==0)$fatal(1,"overrun");
  end
  $display("PASS 1441792 loader and independent readback offsets");$finish;
 end
endmodule"""
    spi.run('addresses',root/TREE,'addresses',tb,
            'nes_domain_reset124 nes_rom_loader nes_rom_physical nes_rom_boot',OUT=root)


def boundary(root):
    """Exercise real BEGIN and STOP across the unrelated memory and NES clocks."""
    board=root/TREE
    live=(board/'nes_live_joint.sv').read_text()
    sync=live[live.index(' wire page_mem;'):live.index(' nes_probe dut(.*);')]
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
  .mx_192(page_mem),.load_ready(ready),
  .loaded(loaded),.run_enable(running),.boot_fault(failed),.spi_fault(spi_failed),
  .source_ready204(source),.source_epoch204(epoch),.loaded_bytes(count),
  .rom_request(1'b0),.rom_address(22'b0));
 // Hold the backend idle between the address probes. Sample before the next edge.
 nes_rom_early service(.mx_192(mx_192),.clk(clk),.reset(!source),
  .rom_ready(1'b1),.rom_response(1'b0),.rom_error(1'b0),.rom_request(req),.rom_address(rom_addr),
  .cpu_address_valid(1'b1),.cpumem_read(1'b1),.cpumem_addr(address),.cpu_sample(1'b0),
  .ppu_address_valid(pattern),.ppumem_read(pattern),.ppumem_addr(pattern_addr),
  .ppu_sample(1'b0),.ppu_prefetch_valid(advance),.ppu_prefetch_address(pattern_addr));
 always @(posedge clk) if(source && (!running || !loaded || failed || spi_failed ||
    page_mem!==mx_192 ||
    count!==(dut.mx_small ? 20'ha0000 : 20'hc0000)))$fatal(1,"unsafe admission");
 int n,id,arg,limit;
 initial begin
  address='h380000;
  for(int phase=0;phase<9;phase++)for(int m=0;m<3;m++)begin
   reset=1;repeat(8)@(negedge clk);#(phase*5+1);reset=0;
   repeat(5)@(negedge mem);
   id=m==2 ? 'h88 : m==1 ? 'ha0 : 'h9f;
   n=m[0] ? 'ha0000 : 'hc0000;
   limit='h240000;
   arg=67 | (m<<2);
   packet('h60,0,arg);packet('h62,n,0);
   if(source!==0 || running!==0 || loaded!==1 || count!==n)$fatal(1,"before start");
   for(int pass=0;pass<2;pass++)begin
    packet('h63,n,0);packet('h65,0,0);
    if(rx[1]!==id[7:0] || source!==1 || epoch!==1 || mx_192!==m[1] || dut.mx_small!==m[0])$fatal(1,"profile %d/%d",m,phase);
    @(negedge clk);
    address='h80000-1;#1;if(req!==1 || rom_addr!=='h80000-1)$fatal(1,"PRG");
    address='h80000;#1;if(req!==0)$fatal(1,"PRG overrun");
    address='h380000;#1;if(req!==0)$fatal(1,"RAM");
    for(int k=0;k<2;k++)begin
     pattern=!k;advance=k;
     pattern_addr=limit-1;#1;if(req!==1 || rom_addr!==limit-1)$fatal(1,"CHR plane");
     pattern_addr=limit;#1;if(req!==0)$fatal(1,"CHR overrun");
     pattern_addr='h220000;#1;if(req!==1)$fatal(1,"CHR bit 17");
     pattern_addr='h200000;#1;if(req!==m[1])$fatal(1,"bank 0");
     pattern_addr='h202000;#1;if(req===m[1] || $isunknown(req))$fatal(1,"bank 8");
     pattern=0;advance=0;
    end
    packet('h64,n,pass==0);repeat(5)@(negedge clk);
    if(source!==0 || running!==0 || spi_failed || failed)$fatal(1,"STOP");
   end
   packet('h63,n,0);
   if(!spi_failed || running || source)$fatal(1,"unverified restart");
  end
  $display("PASS dual-clock geometry 27 starts 27 retained resumes 27 revoked restarts");$finish;
 end
endmodule"""
    spi.run('boundary',board,'boundary_tb',tb,
            'nes_domain_reset124 nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi '
            'nes_source_epoch207 nes_spi_boot nes_rom_service',OUT=root)
    print('PASS boundary',flush=True)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    errors=[]
    cases=sys.argv[2:]
    if 'writes' in cases and 'physical' not in cases:cases.insert(cases.index('writes'),'physical')
    for key in cases:
        try:
            if key=='cold':
                for game in GAMES:cold(root,game)
            elif key in ('registers','boot','mixed','writes'):
                for name in CARTS:
                    if key=='writes' and name=='192':continue
                    {'registers':registers,'boot':boot,'mixed':mixed_path,'writes':full_load}[key](root,name)
                    print('PASS',key,name,flush=True)
            elif key=='physical':
                for name in ('mx195','mx195s'):
                    physical(root,name)
                    print('PASS physical',name,flush=True)
            elif key=='boundary':boundary(root)
            elif key=='addresses':addresses(root)
            elif key.startswith('old-'):play(root,key[4:],True)
            else:play(root,key)
        except Exception:
            traceback.print_exc()
            errors.append(key)
    if errors:raise SystemExit(str(errors))
