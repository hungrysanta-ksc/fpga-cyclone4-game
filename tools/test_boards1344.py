# SPDX-License-Identifier: MIT
"""AxROM/UxROM, cold and retained boot, capture, in-game save and restore."""
import sys,shutil
from prepare_boards1344 import OUT,TREE
from play_boards1344 import GAMES,CARTS,SCENES,rom,chip,CONFIG,family,au
import test_boards1340 as prev
from test_boards1328 import ax,ux,legacy
from test_cart1102 import run
from test_boards1311 import change
import loader_cart1102 as spi


from unittest.mock import patch
import test_cart1134



def play(root,key,boot=False):
    game=SCENES[key]
    name,crc=GAMES[game]
    is_ax=name in ('m7','ax256')
    fixed=int(name!='unh')
    wide=int(chip(game)[1]==19)
    if game in au.GAMES:
        profile=ax if game=='rash' else ux if game in ('hera','dq2') else legacy
        frame=int((au.CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
        buttons=None if profile is legacy else profile.pad(game,frame)
        with patch.object(profile,'OUT',au.CAP):
            initial=profile.scene(key)
    else:
        buttons=prev.BUTTONS[game]
        initial=prev.scene(key)
    def adapt(tb):
        tb=change(tb,'nes_rom_early service(',f"nes_rom_early service(.ax_small(1'b{wide}),")
        tb=change(tb,'nes_probe core(',f"nes_probe core(.ax_small(1'b{fixed}),.ux_config(4'd{CONFIG[game]}),")
        if not boot:return tb
        vector=(32768 if is_ax else 1<<chip(game)[1])-4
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
    run(key,OUT=folder,GAMES={key:(TREE,crc)},CARTS={TREE:chip(game)},seed=lambda _:initial,rom=lambda _:rom(game),
        buttons=buttons,adapt=adapt,record_trace=True,boot_only=boot)
    if boot:
        shutil.copyfile(folder/f'{key}-vsim.log',root/f'cold-{key}-vsim.log')
    else:
        with patch.object(test_cart1134,'OUT',root):
            test_cart1134.replay(key,root/TREE,'replay-1344-')
    print('PASS',root.name,key,'boot' if boot else 'scene',flush=True)


def masks(root):
    """Drive two independent left-edge bits on the same CHR RAM game."""
    from plan_cart1106 import fields
    original=fields('argos',OUT=root,edition=1344)[4]
    assert len(original)==224 and not any(r>>49&1 for r in original)
    simulate=spi.run
    for mode in range(5):
        name='mask'+str(mode)
        def inject(n,b,top,body,units,**kw):
            bits=str(mode) if mode<4 else '(scanline==108 ? 1 : 0)'
            body=change(body,"if(0 && display_mask[3])display_mask[2:1]=2'b01;",
                        "if(display_mask[3])display_mask[2:1]="+bits+";")
            return simulate(n.replace('argos',name),b,top,body,units,**kw)
        with patch.object(test_cart1134,'OUT',root),patch.object(spi,'run',inject):
            test_cart1134.replay('argos',root/TREE,'replay-1344-')
        rows=fields(name,OUT=root,edition=1344)[4]
        assert len(rows)==224
        assert {y for y,r in enumerate(rows) if r>>49&1}==({100} if mode==4 else set())
        assert all((r>>37)&3==(mode&3) for r in rows if not (r>>49&1))
    print('PASS independent masks',flush=True)


def checkpoint(root,key):
    spi.checkpoint(OUT=root,CARTS={TREE:chip(SCENES[key])},cart_name=TREE,scene=key)
    shutil.copyfile(root/'checkpoint-vsim.log',root/f'{key}-checkpoint-vsim.log')
    print('PASS SPI',key,flush=True)


def stream(root,game):
    import json
    board=root/TREE
    report=json.loads((family(game).OUT/'streams/report.json').read_bytes())[game]
    axrom=game in ('rash','toads')
    flags=(0x8007 if axrom else 0x8002) | (CONFIG[game]<<16) | (int(GAMES[game][0]!="unh")<<20)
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
 int fd,a,v,busbyte,low,high,screen,n,frames=0,writes=0;
 initial begin
  tick();reset=0;tick();
  fd=$fopen("pins.txt","r");
  if(!fd)$fatal(1,"open");
  while(!$feof(fd))begin
   n=$fscanf(fd,"%d %d %d %d %d %d",a,v,busbyte,low,high,screen);
   if(n==6)begin
    if(a!=0)begin
     cpumem_din=busbyte;
     write_reg(a,v);writes++;
    end else frames++;
    addr='h8000;ppu='h2000;#1;
    if(!ok || prg!==(low<<14) || a10!==screen[0])$fatal(1,"lower page/screen frame %d",frames);
    addr='hffff;#1;
    if(!ok || prg!==((high<<14)+16383))$fatal(1,"upper frame %d",frames);
   end else if(!$feof(fd))$fatal(1,"partial vector");
  end
  $display("PASS latch stream frames=%0d writes=%0d",frames,writes);$finish;
 end
endmodule"""
    units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(board/'cart_nrom.sv').read_text()+'\n'
    log=spi.run('stream-'+game,board,'cart1104_tb',units+tb,'',OUT=root,pins=family(game).OUT/'streams'/(game+'.txt'))
    assert f"PASS latch stream frames=7212 writes={report['writes']}" in log
    print('PASS stream',game,flush=True)


def boundary(root):
    """Exercise real BEGIN and STOP across the unrelated memory and NES clocks."""
    board=root/TREE
    live=(board/'nes_live_joint.sv').read_text()
    sync=live[live.index(' wire [3:0] ux_config_raw;'):live.index(' nes_probe dut(.*);')]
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
  .ux_config(ux_config_raw),.ax_small(ax_mem),.load_ready(ready),
  .loaded(loaded),.run_enable(running),.boot_fault(failed),.spi_fault(spi_failed),
  .source_ready204(source),.source_epoch204(epoch),.loaded_bytes(count),
  .rom_request(1'b0),.rom_address(22'b0));
 // Hold the backend idle between the address probes. Sample before the next edge.
 nes_rom_early service(.ax_small(ax_small && |ux_config[3:2]),.clk(clk),.reset(!source),
  .rom_ready(1'b1),.rom_response(1'b0),.rom_error(1'b0),.rom_request(req),.rom_address(rom_addr),
  .cpu_address_valid(1'b1),.cpumem_read(1'b1),.cpumem_addr(address),.cpu_sample(1'b0),
  .ppu_address_valid(1'b0),.ppumem_read(1'b0),.ppu_sample(1'b0),.ppu_prefetch_valid(1'b0));
 always @(posedge clk) if(source && (!running || !loaded || failed || spi_failed ||
    ax_mem!==ax_small || ux_config_raw!==ux_config ||
    count!==(ax_small ? (|ux_config[3:2] ? 20'h80000 : 20'h40000) : (20'h08000<<ux_config[3:2]))))$fatal(1,"unsafe admission");
 int n,id,arg,cfg;
 initial begin
  address='h380000;
  // Check even and odd BEGIN bytes, including illegal legacy aliases.
  for(int b=0;b<256;b++)begin
   reset=1;repeat(8)@(negedge clk);reset=0;repeat(5)@(negedge mem);
   packet('h60,0,b);
   if(((b%4)>=2 && b<80) || (b>>1)==41 || (b>>1)==65)begin
    if(spi_failed || failed || loaded || running)$fatal(1,"BEGIN %h rejected",b);
   end else if(spi_failed!==1 || loaded || running || source)$fatal(1,"invalid BEGIN %h",b);
  end
  for(int phase=0;phase<4;phase++)for(int m=0;m<22;m++)begin
   reset=1;repeat(8)@(negedge clk);#(phase*5+1);reset=0;
   repeat(5)@(negedge mem);
   cfg=m<16 ? m : m==21 ? 8 : m-16;
   id=m<16 ? 'ha4 : m==21 ? 'h82 : m==20 ? 'had : m[0] ? 'hb0 : 'h9d;
   n=m<16 ? ('h8000<<(m>>2)) : m>=20 ? 'h80000 : 'h40000;
   arg=m<16 ? 3 | ((m^8)<<2) : m==21 ? 131 : 67 | (cfg<<2);
   packet('h60,0,arg);packet('h62,n,0);
   if(source!==0 || running!==0 || loaded!==1 || count!==n)$fatal(1,"before start");
   for(int pass=0;pass<2;pass++)begin
    packet('h63,n,0);packet('h65,0,0);
    if(rx[1]!==id[7:0] || source!==1 || epoch!==1 || ax_small!==(m>=16) ||
       ux_config!==cfg[3:0])$fatal(1,"profile %d/%d",m,phase);
    @(negedge clk);
    address=n-1;#1;if(req!==1 || rom_addr!==n-1)$fatal(1,"last byte");
    address=m>=20?'h80000:'h40000;#1;if(req!==0)$fatal(1,"overrun");
    address='h40000;#1;if(req!==(m>=20))$fatal(1,"bank 16");
    address='h380000;#1;if(req!==0)$fatal(1,"RAM");
    packet('h64,n,pass==0);repeat(5)@(negedge clk);
    if(source!==0 || running!==0 || spi_failed || failed)$fatal(1,"STOP");
   end
   packet('h63,n,0);
   if(!spi_failed || running || source)$fatal(1,"unverified restart");
  end
  $display("PASS dual-clock geometry 88 starts 88 retained resumes 88 revoked restarts 256 BEGIN values");$finish;
 end
endmodule"""
    spi.run('boundary',board,'boundary_tb',tb,
            'nes_domain_reset124 nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi '
            'nes_source_epoch207 nes_spi_boot nes_rom_service',OUT=root)
    print('PASS boundary',flush=True)


def boot(root,name):
    fixed=int(name!='unh')
    size=1<<CARTS[name][1]
    arg=dict(m7=130,unh=2,ax256=70,uorb=66,ux512=82)[name]
    bus=(spi.TESTS/'namco1099_loader.sv').read_text()
    tb=bus[:bus.index(' nes_rom_spi_check')].replace("8'h92",f"8'h{CARTS[name][0]:02x}")
    tb+="""
 wire ax_small;wire [3:0] ux_config;
 bit nes=0;
 always #23 nes=!nes;
 wire mem_ready,immutable,writing;
 wire [31:0] epoch;
 wire local_reset=reset || !running;
 nes_spi_boot top(.ux_config(ux_config),.ax_small(ax_small),.clk(nes),.mem_clk(clk),.reset(reset),.source_local_reset207(local_reset),
  .read_reset(local_reset),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.spi_miso(miso),
  .load_ready(ready),.loaded(loaded),.run_enable(running),.loaded_bytes(count),
  .boot_fault(failed),.spi_fault(spi_failed),.boot_error(error),
  .source_ready204(mem_ready),.source_rom204(immutable),.source_write204(writing),.source_epoch204(epoch),
  .rom_request(1'b0),.rom_address(22'b0),.psram_oe(oe),.psram_data(psram_data));
 wire check_fault_wire=top.check_fault;
 always @(posedge clk) if(top.check_response)begin
  if(top.check_response_address!==top.check_address ||
     top.boot.check_pins!=={2'b00,top.check_address})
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
  restart();packet('h65,0,0);if(rx[1]!=='hd2)$fatal(1,"identity");
  packet('h60,0,86);if(!spi_failed || ready)$fatal(1,"legacy");
  restart();packet('h60,0,@BEGIN@);packet('h60,0,@OTHER@);
  if(!spi_failed || ax_small!==@SHORT@)$fatal(1,"changed geometry");
  for(int fast=0;fast<=1;fast++)begin
   restart();packet('h60,0,@BEGIN@+fast);
   if(ax_small!==@SHORT@)$fatal(1,"geometry");
   // Skip the middle writes, then issue the last real write and checked read.
   if(!fast)begin
    packet('h61,0,'h41);#1000;
    if(count!==1 || spi_failed || failed)$fatal(1,"first write");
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
   force top.loaded_bytes=N-1;
   #1;if(mem_ready!==0)$fatal(1,"partial");
   force top.loaded_bytes=20'h60000^N;
   #1;if(mem_ready!==0)$fatal(1,"opposite size");
   release top.loaded_bytes;
   repeat(16)@(negedge nes);
   if(mem_ready!==1)$fatal(1,"recovery");
   packet('h64,N,0);status(2,N);
   if(mem_ready!==0 || lease!==0)$fatal(1,"exit");
  end
  $display("PASS 1344 debug and fast boot, capture, retire, retained restart, wrong length, STOP");
  $finish;
 end
endmodule
"""
    files='nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi nes_domain_reset124 nes_source_epoch207 nes_spi_boot nes_capture_lease201'
    tb=tb.replace('@BEGIN@',str(arg)).replace('@OTHER@',str(130 if arg!=130 else 2)).replace('@SHORT@',str(fixed))
    tb=tb.replace("N='ha0000",f"N={size}")
    spi.run('boot-'+name,root/TREE,'namco1099_loader',tb,files,OUT=root)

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
  .ux_total(20'h80000),.load_chr32(1'b0),
  .load_begin(begin_load),.load_valid(valid),.load_end(end_load),.load_data(data),
  .start(1'b0),.stop(1'b0),.load_ready(ready),.loaded(loaded),.loaded_bytes(count),
  .fault(fault),.load_address(address),.load_pin_data(pins),.load_drive(drive),
  .load_1ce(ce1),.load_2ce(ce2),.load_we(we),.load_oe(oe),.load_bhe(hi),.load_ble(lo));
 task tick;#2.976;clk=1;#2.976;clk=0;endtask
 int cycles,strobe,p;
 initial begin
  repeat(4)tick();reset=0;repeat(8)tick();begin_load=1;tick();begin_load=0;
  repeat(5)tick();
  for(int i=0;i<524288;i++)begin
   if(ready!==1 || count!==i || fault)$fatal(1,"not ready %h",i);
   p=i;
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
  if(loaded!==1 || fault || count!==524288)$fatal(1,"end");
  $display("PASS 524288 writes, address chip lane data and 64 clocks");$finish;
 end
endmodule"""
    spi.run('full-load',root/TREE,'full_load_tb',tb,'nes_rom_loader',OUT=root,timeout=900)


def registers(root):
    board=root/TREE
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().split(' initial begin')[0]
    tb=change(tb,' cart_top dut(','''
 logic [63:0] flags;
 bit wide;
 bit load;
 wire [63:0] saved;
 wire conflict;
 cart_top dut(.prg_mask({2'b0,wide,18'h3ffff}),.flags(flags),.prg_conflict(conflict),.SaveStateBus_Dout(saved),.Savestate_MAPRAMAddr(13'd0),''')
    tb=tb.replace("Bus_load(1'b0)","Bus_load(load)").replace("Bus_wren(1'b0)","Bus_wren(load)")
    tb=tb.replace("Bus_Adr(10'd0)","Bus_Adr(10'd32)").replace("Bus_Din(64'd0)","Bus_Din({56'd0,data})")
    tb+="""
 int mask,expected,mirror,cfg;
 bit ax,ram;
 initial begin
  for(int m=21;m>=0;m--)begin
   cfg=m<16 ? m : m==21 ? 8 : m-16;
   ax=m==17 || m==19 || m==21;
   wide=m>=20;
   ram=m==16 || m==18 || m==20;
   flags=(ax ? 'h8007 : 'h8002) | (cfg<<16) | ((m>=16)<<20);
   mask=m<16 ? ((2<<(m>>2))-1) : wide ? 31 : ax ? 23 : 15;
   wr=0;addr='h6000;#1;
   if(ok!==ram || prg!==(ram?'h3c0000:'h3fffff))$fatal(1,"PRG RAM low %d",m);
   addr='h7fff;#1;
   if(ok!==ram || prg!==(ram?'h3c1fff:'h3fffff))$fatal(1,"PRG RAM high %d",m);
   wr=1;#1;if(ok!==ram)$fatal(1,"RAM write access %d",m);
   wr=0;reset=1;tick();reset=0;tick();
   if(saved!==0)$fatal(1,"cold");
   for(int k=0;k<256;k++)begin
    write_reg('h8000,k);
    expected=k&mask;
    if(saved!==expected || conflict!==(m!=21 && !(cfg&2)))$fatal(1,"write or conflict %d",m);
    write_reg('h7fff,0);
    if(saved!==expected)$fatal(1,"low write");
    write_reg('hffff,0);
    load=1;data=k;tick();load=0;tick();
    if(saved!==expected)$fatal(1,"load");
    for(int q=0;q<4;q++)begin
     addr='h8000+q*8192+8191;ppu='h2000+q*1024;#1;
     mirror=ax ? k>>4 : ((m>=16 || (m&1))?q:q>>1);
     if(!ok || prg!==(ax?((expected&15)<<15)+(addr&32767):((q<2?expected:mask)<<14)+(addr&16383))
        || a10!==mirror[0] || chr!=='h3a0000+mirror[0]*1024)$fatal(1,"PRG or CIRAM %d %d %d",m,k,q);
     ppu=q*2048+2047;#1;if(!ca || chr!=='h200000+ppu || hint!==chr)$fatal(1,"CHR RAM");
    end
   end
  end
  $display("PASS 22 modes 5632 latch byte writes and restores");$finish;
 end
endmodule"""
    units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(board/'cart_nrom.sv').read_text()+'\n'
    spi.run('registers',board,'cart1104_tb',units+tb,'',OUT=root)


def selector(root):
    tb="""`timescale 1ns/1ps
module selector_tb;
 bit clk,reset,enable=1,stop,ss;
 wire selected;
 nes_plan_spi200 dut(.clk(clk),.reset(reset),.enable(enable),.stop(stop),.SPI_SS(ss),.selected(selected));
 initial begin
  for(int n=0;n<256;n++)begin
   dut.command=n;dut.count=1;#1;
   if(selected!==(n>='he8 && n<='heb))$fatal(1,"selector %h",n);
   ss=1;#1;if(selected!==0)$fatal(1,"SS");ss=0;
   stop=1;#1;if(selected!==0)$fatal(1,"STOP");stop=0;
   enable=0;#1;if(selected!==0)$fatal(1,"disabled");enable=1;
   reset=1;#1;if(selected!==0)$fatal(1,"reset");reset=0;
   dut.count=0;#1;if(selected!==0)$fatal(1,"idle");
  end
  $display("PASS 256 SPI commands and five inhibit conditions");$finish;
 end
endmodule"""
    spi.run('selector',root/TREE,'selector_tb',tb,'nes_domain_reset124 nes_plan_spi200',OUT=root)


def epoch(root):
    tb="""`timescale 1ns/1ps
module epoch_tb;
 bit clk,rst,go;
 nes_source_epoch207 dut(.mem_clk(clk),.nes_clk(clk),.reset(rst),.local_reset(rst),.load_begin(go),
  .load_valid(1'b0),.loaded(1'b1),.run_enable(1'b1),.loader_fault(1'b0),.ux_total(20'h80000),.loaded_bytes(20'h80000));
 task tick;#5;clk=1;#5;clk=0;endtask
 initial begin
  rst=1;tick();rst=0;
  dut.serial=32'hfffffffd;go=1;
  tick();if(dut.serial!=='hfffffffe || dut.at_max || dut.exhausted)$fatal(1,"near");
  tick();if(dut.serial!=='hffffffff || !dut.at_max || dut.exhausted)$fatal(1,"last");
  tick();if(dut.serial!=='hffffffff || !dut.exhausted)$fatal(1,"wrap");
  go=0;repeat(12)tick();if(dut.source_ready!==0)$fatal(1,"admit");
  rst=1;tick();rst=0;go=1;tick();go=0;repeat(12)tick();
  if(dut.exhausted || dut.at_max || dut.serial!==1 || dut.source_ready!==1)$fatal(1,"reset");
  $display("PASS serial exhaustion and reset");$finish;
 end
endmodule"""
    spi.run('epoch',root/TREE,'epoch_tb',tb,'nes_domain_reset124 nes_source_epoch207',OUT=root)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    errors=[]
    for key in sys.argv[2:] or ['cold',*SCENES,'checkpoint','full','masks','selector','registers','epoch','boundary','boot','streams']:
        try:
            if key=='cold':
                for k in SCENES:play(root,k,True)
            elif key=='checkpoint':
                for k in SCENES:checkpoint(root,k)
            elif key=='full':full_load(root)
            elif key=='registers':registers(root)
            elif key=='masks':masks(root)
            elif key=='selector':selector(root)
            elif key=='epoch':epoch(root)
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
