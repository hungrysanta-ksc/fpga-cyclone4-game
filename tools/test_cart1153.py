from play_cart1153 import *
from test_cart1102 import run
import loader_cart1102 as spi
import struct,hashlib

SAMPLES=[2,7,20,22,33]
SAVE=37

def regs(frame):
    text=(OUT/'dq1.states').read_text().split('FRAME '+str(frame)+'\n')[1].split('FRAME ')[0]
    return dict(row.split('=',1) for row in text.splitlines() if '=' in row)

def scene(key,base=OUT):
    meta,data=(base/(key+'.trace')).read_bytes().split(b'\n',1)
    frame,pc,sp,ps,a,x,y,ctrl,mask,sel,mir,ram,latch,irq,bank,v,t,line,dot,*reg=map(int,meta.split())
    r=regs(frame)
    state=bytearray(79624)
    def wd(n,w):struct.pack_into('<Q',state,n*8,w)
    wd(0,19906<<32)
    wd(1,0xe000000000ea0000 | (sp<<24) | pc)
    wd(2,1|(ps<<2)|(a<<10)|(x<<18)|(y<<26)|(7<<34))
    wd(5,((ctrl>>2)&14)|((ctrl&128)>>3)|(mask<<5)|(1<<13))
    wd(7,dot | 512 | (line<<14) | (1<<26))
    wd(12,((ctrl>>2)&1)|(v<<1)|(t<<16))
    wd(20,0x87fff)
    def page(i):
        b=int(r['mapper.prgBanks'+str(i)])
        return b&31 | (b&128)>>2
    wd(33,page(1)|(page(2)<<6)|(page(3)<<12)|((page(4)&31)<<18)|
       ((int(r['mapper.chrBanks7'])&7)<<23)|(10<<26)|(3<<30)|
       (int(r['mapper.irqCounterTarget'])<<32)|((r['mapper.irqEnabled']=='true')<<40)|((r['mapper.irqPending']=='true')<<41))
    state[520:776]=data[4096:4352]
    for i,value in enumerate(data[4352:4384]):state[64+8*(i%4)+i//4]=value&63
    rest=data[4384:]
    for i in range(3):
        size=struct.unpack_from('<I',rest)[0]
        if size:
            assert size==(65536 if i==2 else 8192)
            pos=1800 if i==2 else 71432
            state[pos:pos+size]=rest[4:4+size]
        rest=rest[4+size:]
    assert rest[1024:].startswith(b'\x89PNG') and len(state)==79624
    # 225 + 8192 words = 67336, followed by 2 KiB CIRAM and 2 KiB CPU.
    state[67336:69384]=data[2048:4096]
    state[69384:71432]=data[:2048]
    return state

def adapt(tb):
    tb=tb.replace("!ppu_valid || ppu_rom_data!==pattern[pa[15:0]]","$isunknown(pq) || pq!==sram[pa[15:0]]")
    tb=tb.replace('2785','9953').replace('5570','19906').replace('44000','280000').replace('5200000','13000000')
    tb=tb.replace("pa[21:13]==9'h100","pa[21:16]==6'h20").replace('core.native_chr_logical,pa,',"core.native_chr_logical,{pa[21:16],3'd0,pa[12:0]},")
    tb=tb.replace(' nes_checkpoint_memory #',""" wire [18:0] ext;
 wire oe,we,en;
 wire [7:0] value;
 reg [7:0] sram[0:65535];
 wire [7:0] qmem;
 assign #3 qmem=oe?8'hzz:sram[ext[15:0]];
 always @(negedge clk) if(!we)begin
   if(!oe || !en || ext[18:16]!=7)$fatal(1,"write control");
   sram[ext[15:0]]=value;
 end
 always @(posedge clk) if(init_done && !reset && mem.region[3].pattern.patterns.new_write && mem.region[3].pattern.patterns.phase!=0)$fatal;
 nes_checkpoint_memory #""")
    tb=tb.replace(' mem(.clk(clk)',""" mem(.render(core.tap_ce && core.scanline<240 && |core.native_display_mask[4:3]),
 .held(1'b0),.ram_addr(ext),.ram_q(qmem),.oe_n(oe),.we_n(we),.drive_data(en),.write_data(value),.ppumem_read(pr),.clk(clk)""")
    tb=tb.replace('if(loads!=WORDS)',"""for(int k=0;k<65536;k++)if(sram[k]!==checkpoint[225+k/8][8*(k%8)+:8])$fatal(1,"state CHR %d",k);
  if(loads!=WORDS)""")
    return tb

def glyph(tb):
    # A glyph is transferred from the font bank during the NMI.
    tb=adapt(tb)
    before,after=scene('dq122'),scene('dq122',OUT/'following')
    changed=[i for i in range(65536) if before[1800+i]!=after[1800+i]]
    assert len(changed)==8 and all(i>>13==4 for i in changed)
    checks=''.join(f"if(sram[{i}]!==8\'d{after[1800+i]})$fatal(1,\"glyph {i}\");" for i in changed)
    return tb.replace('wait(complete);','wait(complete);'+checks+'$display("PASS CHR glyph restored and updated");')

def trial(i):
    key='dq1'+str(i)
    name='m5d'
    buttons=pad('dq1',60*i)
    run(key,OUT=OUT,CARTS=CARTS,GAMES={key:GAMES['dq1']},rom=lambda _:rom("dq1"),seed=scene,buttons=buttons,pins_only=i!=SAVE,adapt=glyph if i==22 else adapt)
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace(" dut("," dut(.snapshot_conflict(1'b0),")
    spi.run('replay-1153-'+key,OUT/name,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))
    pins=(OUT/(key+'-pins.txt')).read_bytes()
    (OUT/(key+'-pad.txt')).write_text(f'{60*i} {buttons} {hashlib.sha256(pins).hexdigest()}')

def boot(old=False,*,root=OUT,name='m5d',profile=0xb6,size=0x40000,adapt_boot=None):
    bus=(spi.TESTS/'namco1099_loader.sv').read_text()
    tb=bus[:bus.index(' nes_rom_spi_check')].replace("8'h92",f"8'h{profile:02x}")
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
 localparam int N='h40000;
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
   force top.loaded_bytes=21'h03ffff;
   #1;if(mem_ready!==0)$fatal(1,"partial");
   release top.loaded_bytes;
   repeat(16)@(negedge nes);
   if(mem_ready!==!OLD)$fatal(1,"recovery");
   packet('h64,N,0);status(2,N);
   if(mem_ready!==0 || lease!==0)$fatal(1,"exit");
  end
  if(OLD)$display("PASS reproduced 1151 blocked capture after START");
  else $display("PASS 1153 debug and fast boot, capture, retire, retained restart, wrong length, STOP");
  $finish;
 end
endmodule
"""
    files='nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi nes_domain_reset124 nes_source_epoch207 nes_spi_boot nes_capture_lease201'
    tb=tb.replace("N='h40000",f"N='h{size:x}").replace("21'h03ffff",f"21'h{size-1:06x}")
    if adapt_boot:tb=adapt_boot(tb)
    spi.run('boot-'+(root.name if name=='m5d' else name),root/name,'namco1099_loader',tb.replace('@OLD@',str(int(old))),files,OUT=root)


def loader():
    tb=(spi.TESTS/'namco1099_loader.sv').read_text().replace("8'h92","8'hb6").replace(".short_prg(short_prg),","")
    tb=tb.replace('half<=1','half<=0').replace("prg=half?'h20000:'h40000;n=prg*2;","prg='h40000;n=prg;")
    tb=tb.replace("edge_write(prg-1);edge_write(prg);edge_write(prg+8);","edge_write('h1ffff);edge_write('h20000);")
    tb=tb.replace("21'h100000","21'h20000").replace('PASS N163','PASS m5d')
    tb=tb.replace("b[6]=crc;","b[6]=crc ^ bad_crc;").replace("byte rx[8];","byte rx[8]; bit bad_crc=0;")
    tb=tb.replace("n=prg;", """n=prg;
   restart();bad_crc=1;packet('h60,0,2);bad_crc=0;
   if(!spi_failed || ready || running)$fatal(1,"bad CRC");""")
    tb=tb.replace("16'ha6a6","16'ha65b").replace("rx[3]!==8'ha6","rx[3]!==expected")
    tb=tb.replace("packet('h68,address,8'ha6);","packet('h68,address,expected);")
    tb=tb.replace("task automatic readback(input int address);","""task automatic readback(input int address);
  byte expected;
  expected=address[0]?8'h5b:8'ha6;""")
    tb=tb.replace("readback(0);","""readback(0);readback(1);
   @(negedge clk);endpoint.check_next='h1ffff;
   readback('h1ffff);readback('h20000);""")
    spi.run('loader-m5d',OUT/'m5d','namco1099_loader',tb,'nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi',OUT=OUT)


def registers():
    b=OUT/'m5d'
    tb=(spi.TESTS/'cart1118_tb.sv').read_text().split(' task reload')[0].replace('@SHORT@','0')
    tb=tb.replace(' cart_top dut(',''' bit [8:0] line,dot;
 bit render;
 cart_top dut(.render(render),.line(line),.dot(dot),''')
    tb+="""
 initial begin
  tick();reset=0;addr='hfffc;#1;
  if(!ok || prg!=='h3fffc)$fatal(1,"vector");
  for(int q=0;q<4;q++)for(int i=0;i<32;i++)begin
   put('h5114+q,128|i);
   addr='h8000+q*8192+'h1fff;#1;
   if(!ok || prg!==i*8192+8191)$fatal(1,"PRG %h",prg);
  end
  addr='h7fff;wr=1;#1;if(ok)$fatal(1,"protected");
  put('h5102,2);put('h5103,1);
  addr='h7fff;wr=1;#1;if(!ok || prg!=='h3c1fff)$fatal(1,"RAM");
  put('h5105,'h44);
  for(int i=0;i<4;i++)begin
   ppu='h2000+i*1024;#1;if(a10!==i[0])$fatal(1,"mirror");
  end
  for(int i=0;i<8;i++)begin
   put('h5127,i);
   for(int p=0;p<8192;p++)begin
    ppu=p;#1;if(chr!=='h200000+i*8192+p || hint!==chr)$fatal(1,"CHR");
   end
  end
  put('h5203,150);put('h5204,128);addr=0;dot=3;line=149;render=1;tick();
  if(irq)$fatal;line=150;tick();addr='h5204;#1;if(!irq || !drive || dout!=192)$fatal;
  tick();if(irq)$fatal;
  $display("PASS MMC5 reset, 128 PRG selections, WRAM, CIRAM, IRQ and 65536 CHR addresses");
  $finish;
 end
endmodule
"""
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    spi.run('registers-m5d',b,'cart1118_tb',units+tb,'',OUT=OUT)

def snapshot():
    tb="""\x60timescale 1ns/1ps
module pattern_test;
 bit clk,reset=1,rd,wr,render,start,retire,read_req;
 bit [15:0] addr,gen=7;
 bit [12:0] query;
 wire [7:0] q,data,result,write_data;
 wire [18:0] ram_addr;
 wire [12:0] index;
 wire oe_n,we_n,drive_data,held,stable,invalid,conflict,can_start,response,error;
 reg [7:0] sram[0:65535];
 wire [7:0] ram_q;
 assign #18 ram_q=oe_n?8'hzz:sram[ram_addr[15:0]];
 always @(negedge clk)if(!we_n)begin
  if(!drive_data || !oe_n || ram_addr[18:16]!=7)$fatal;
  sram[ram_addr[15:0]]=write_data;
 end
 nes_pattern64 dut(.clk(clk),.reset(reset),.clear_mem(1'b0),.live(1'b1),.rd(rd),.wr(wr),.render(render),.addr(addr),
 .value(8'hfe),.service(1'b0),.q(q),.ram_addr(ram_addr),.oe_n(oe_n),.we_n(we_n),.drive_data(drive_data),
 .ram_q(ram_q),.write_data(write_data),.held(held),.stable(stable),.invalid(invalid),.read_addr(index),.data(data));
 nes_chr_snapshot lease(.clk(clk),.reset(reset),.start(start),.collecting(1'b1),.discard(1'b0),.retire(retire),
 .start_gen(16'd7),.retire_gen(gen),.can_start(can_start),.conflict(conflict),.scan_addr(index),.scan_data(data),
 .read_req(read_req),.cancel(1'b0),.read_addr({5'd0,query}),.read_gen(gen),.response(response),.error(error),
 .data(result),.held(held),.stable(stable),.invalid(invalid));
 task tick;#23;clk=1;#23;clk=0;endtask
 task read_view(input int pos,val);
   query=pos;read_req=1;tick();if(!response || error || result!==val[7:0])$fatal(1,"view %d %h",pos,result);
   read_req=0;tick();
 endtask
 initial begin
   for(int i=0;i<65536;i++)sram[i]=(i>>13)^i;
   tick();reset=0;addr='h8001;render=1;rd=1;repeat(4)tick();if(q!==5)$fatal;
   render=0;addr='h2001;repeat(4)tick();if(q!==0)$fatal;
   rd=0;repeat(16385)tick();if(!can_start)$fatal;
   start=1;tick();start=0;
   for(int i=0;i<8192;i++)read_view(i,i^4);
   wr=1;addr='h8001;repeat(4)tick();wr=0;tick();if(!conflict || !held || sram[32769]!==254)$fatal;
   read_view(1,5);gen=8;retire=1;read_req=1;tick();if(!held || !error)$fatal;
   gen=7;read_req=0;tick();retire=0;if(held || can_start)$fatal;
   repeat(16385)tick();start=1;tick();start=0;read_view(1,254);
   render=1;rd=1;addr=0;tick();if(!conflict)$fatal;
   reset=1;tick();if(held || response || drive_data || !we_n)$fatal;
   $display("PASS SRAM display snapshot 8192, CPU glyph, concurrent write, stale generation, recapture, STOP");
   $finish;
 end
endmodule"""
    spi.run('snapshot',OUT/'m5d','pattern_test',tb,'nes_checkpoint_memory nes_chr_snapshot',OUT=OUT)

def admission(*,root=OUT,name='m5d',key='dq137',size=0x40000,adapt=None):
    """Do not bypass ownership by replaying only the inner raster module."""
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace('dut.','dut.frame.').replace('nes_native_frame201 #(.TILE_QUERY(0)) dut(', """
 bit start_load,go,send,retire;
 wire ready,rom,writing,blocked,lease,permit;
 wire [31:0] epoch;
 nes_source_epoch207 guard(.mem_clk(clk),.nes_clk(clk),.reset(reset),.local_reset(!go),
   .load_begin(start_load),.load_valid(1'b0),.loaded(go),.run_enable(go),.loader_fault(1'b0),
   .loaded_bytes(21'h040000),.source_ready(ready),.source_is_rom(rom),.source_writing(writing),.live_epoch(epoch));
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
  $display("PASS 1153 live capture and retirement");$finish;
""")
    files='nes_domain_reset124 nes_source_epoch207 nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201 nes_capture_lease201 nes_native_capture201'
    tb=tb.replace("21'h040000",f"21'h{size:06x}")
    if adapt is not None:
        tb=adapt(tb)
    spi.run('admit-'+(root.name if name=='m5d' else name),root/name,'replay1106',tb,files,OUT=root,pins=root/(key+'-pins.txt'))


if __name__=='__main__':
    for key in sys.argv[1:] or ['boot','loader','registers','snapshot',*map(str,[SAVE,*SAMPLES]),'spi','admit']:
        if key=='boot':boot()
        elif key=='admit':admission()
        elif key=='loader':loader()
        elif key=='registers':registers()
        elif key=='snapshot':snapshot()
        elif key=='spi':
            spi.checkpoint(OUT=OUT,CARTS=CARTS,cart_name='m5d',scene='dq137',words=9953)
            for tool in ('vlib','vlog','vsim'):
                (OUT/f'checkpoint-{tool}.log').replace(OUT/f'dq137-checkpoint-{tool}.log')
        else:trial(int(key))
