# SPDX-License-Identifier: MIT
"""Exercise the combined MMC3 loader, mapping and configuration crossings."""
from unittest.mock import patch
from test_boards1356 import prior,masks,change
from prepare_boards1356 import OUT,TREE,MODES
from play_boards1356 import ALL,CARTS
from diff_boards1355 import boot
import loader_cart1102 as spi


def loader(root,name):
    def adapt(tb):
        tb=change(tb,'k!=66 && k!=67 && k!=70 && k!=71 ',
                  ' && '.join(f'k!={m+i}' for m in MODES.values() for i in (0,1)))
        tb=change(tb,"8'hd9","8'hda")
        tb=tb.replace('top.control.vrc_bound','top.control.tv_bound')
        select="{top.wide,top.tv_horizontal,top.tv_small}"
        tb=tb.replace(f"top.vrc_small!==(({MODES[name]}&4)!=0)",f"{select}!==3'd{(MODES[name]>>2)&7}")
        # A different but also legal configuration must be refused.
        tb=tb.replace(f"({MODES[name]}^4)",str(66 if MODES[name]!=66 else 70))
        assert tb.count(select)==2 and 'vrc_' not in tb
        tb=change(tb,'   corrupt=0;',"""   corrupt=0;
   if(!fast)begin
    for(int cancel=0;cancel<2;cancel++)begin
     restart();packet('h60,0,MODE);
     @(negedge clk);top.boot.loader.loaded_bytes=N-1;
     packet('h61,N-1,'h5a);#1000;packet('h62,N,0);status(2,N);
     packet('h66,0,0);
     fork
      packet('h67,0,0);
      begin
       for(int i=0;i<6000 && !top.boot.checked_launch;i++)@(negedge clk);
       if(!top.boot.checked_launch)$fatal(1,"no delayed launch");
       if(cancel)force top.stop=1;else force top.check_enable=0;
       repeat(32)begin
        @(negedge clk);
        if(!oe || top.check_response || running)$fatal(1,"cancelled read");
       end
       release top.stop;release top.check_enable;
      end
     join
    end
   end""".replace('MODE',str(MODES[name])))
        tb=change(tb,'   corrupt=0;',"""   corrupt=0;
   if(!fast)for(int k=0;k<24;k++)begin
    restart();packet('h60,1<<k,MODE);
    if(spi_failed!==1 || top.control.tv_bound || running)$fatal(1,"nonzero BEGIN");
   end""".replace('MODE',str(MODES[name])))
        tb=change(tb,'#120;ss=1;#180;',"""#120;ss=1;#180;
  if(top.control.offset!==addr[23:0] || top.control.offset_nonzero!==(addr!=0))
   $fatal(1,"offset %h actual %h",addr,top.control.offset);""")
        return tb.replace('PASS 1355','PASS 1356')
    boot(root,name,tree=TREE,carts=CARTS,begin=MODES[name],adapt=adapt)


def addresses(root):
    # Exercise every logical address, not only each power-of-two boundary.
    tb="""module addresses;
 bit wide,small_rom;
 bit [19:0] offset;
 bit [21:0] expected,pins;
 wire [19:0] response;
 nes_rom_boot dut(.wide(wide),.tv_small(small_rom),.check_address(offset),.check_response_address(response));
 integer p,n,cases=0;
 initial begin
  force dut.loader.loaded_bytes=offset;
  force dut.check_pins=pins;
  for(int bits=16;bits<=19;bits++)begin
   wide=bits>=18;
   small_rom=!bits[0];
   p=1<<bits;
   n=p+(p>>wide);
   for(int i=0;i<n;i++)begin
    offset=i;
    expected=i<p ? i : 'h200000+i-p;
    pins=expected[21] ? {expected[21:4],expected[2:0],expected[3]} : expected;
    #1;
    if(dut.address_valid!==1 || dut.physical_check_address!==expected ||
       dut.loader.byte_address!==expected || response!==offset ||
       dut.loader.total!==n)$fatal(1,"layout %d %h",bits,i);
    cases++;
   end
   offset=n;#1;if(dut.address_valid!==0)$fatal(1,"overrun");
  end
  $display("PASS MMC3 %0d loader and independent readback offsets",cases);$finish;
 end
endmodule"""
    spi.run('addresses',root/TREE,'addresses',tb,
            'nes_domain_reset124 nes_rom_loader nes_rom_physical nes_rom_boot',OUT=root)


def write_edges(root,name):
    # The address walk covers every byte. Exercise the actual 64-clock
    # physical write separately on both sides of each 64 KiB carry.
    _,p,c,_=CARTS[name]
    size=(1<<p)+(1<<c)
    tb=prior.load_template().replace("163840",str(size)).replace("32768",str(1<<p))
    tb=change(tb,".mc_small(1'bSMALL)",f".wide(1'b{int(p>c)}),.tv_small(1'b{int(bool(MODES[name]&4))})")
    tb=change(tb,'   if(ready!==1 || count!==i || fault)',"""   if(i[15:0]>=16 && i[15:0]<65520)continue;
   if(i[15:0]==65520)begin dut.loaded_bytes=i;tick();end
   if(ready!==1 || count!==i || fault)""")
    tb=change(tb,'  end_load=1;',"""  if(ready!==0 || count!=="""+str(size)+""")$fatal(1,"trailing byte");
  end_load=1;""")
    tb=change(tb,f"PASS {size} writes",f"PASS {32*(size//65536)} boundary writes")
    spi.run('writes-'+name,root/TREE,'full_load_tb',tb,'nes_rom_loader',OUT=root)


def guards(root):
    with patch.multiple(prior,add_masks=masks,OUT=OUT,TREE=TREE,GAMES=ALL,CARTS=CARTS):
        prior.stream(root,'felix')
        for name in MODES:
            prior.registers(root,name,horizontal=not CARTS[name][3])
            loader(root,name)
            write_edges(root,name)
            print('PASS registers/boot',name,flush=True)
    addresses(root)
    boundary(root)


def boundary(root):
    """Exercise real BEGIN and STOP across the unrelated memory and NES clocks."""
    board=root/TREE
    live=(board/'nes_live_joint.sv').read_text()
    sync=live[live.index(' wire wide_mem,tv_mem,tv_h_mem;'):live.index(' nes_probe dut(.*);')]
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
  .wide(wide_mem),.tv_small(tv_mem),.tv_horizontal(tv_h_mem),.load_ready(ready),
  .loaded(loaded),.run_enable(running),.boot_fault(failed),.spi_fault(spi_failed),
  .source_ready204(source),.source_epoch204(epoch),.loaded_bytes(count),
  .rom_request(1'b0),.rom_address(22'b0));
 // Hold the backend idle between the address probes. Sample before the next edge.
 nes_rom_early service(.wide(wide),.tv_small(tv_small),.clk(clk),.reset(!source),
  .rom_ready(1'b1),.rom_response(1'b0),.rom_error(1'b0),.rom_request(req),.rom_address(rom_addr),
  .cpu_address_valid(1'b1),.cpumem_read(1'b1),.cpumem_addr(address),.cpu_sample(1'b0),
  .ppu_address_valid(pattern),.ppumem_read(pattern),.ppumem_addr(pattern_addr),
  .ppu_sample(1'b0),.ppu_prefetch_valid(advance),.ppu_prefetch_address(pattern_addr));
 int n,id,arg,limit,prg;
 always @(posedge clk) if(source && (!running || !loaded || failed || spi_failed ||
    {wide_mem,tv_h_mem,tv_mem}!=={wide,tv_horizontal,tv_small} ||
    count!==n))$fatal(1,"unsafe admission");
 initial begin
  address='h380000;
  for(int phase=0;phase<9;phase++)for(int m=0;m<5;m++)begin
   reset=1;repeat(8)@(negedge clk);#(phase*5+1);reset=0;
   repeat(5)@(negedge mem);
   case(m)
    0: begin id='h89;prg='h20000;limit='h220000;arg=67;end
    1: begin id='h89;prg='h10000;limit='h210000;arg=71;end
    2: begin id='h96;prg='h20000;limit='h220000;arg=75;end
    3: begin id='h7c;prg='h80000;limit='h240000;arg=83;end
    4: begin id='h8b;prg='h40000;limit='h220000;arg=87;end
   endcase
   n=prg+limit-'h200000;
   packet('h60,0,arg);packet('h62,n,0);
   if(source!==0 || running!==0 || loaded!==1 || count!==n)$fatal(1,"before start");
   for(int pass=0;pass<2;pass++)begin
    packet('h63,n,0);packet('h65,0,0);
    if(rx[1]!==id[7:0] || source!==1 || epoch!==1 || {wide,tv_horizontal,tv_small}!==arg[4:2])$fatal(1,"profile %d/%d",m,phase);
    @(negedge clk);
    address=prg-1;#1;if(req!==1 || rom_addr!==prg-1)$fatal(1,"PRG");
    address=prg;#1;if(req!==0)$fatal(1,"PRG overrun");
    address='h380000;#1;if(req!==0)$fatal(1,"RAM");
    for(int k=0;k<2;k++)begin
     pattern=!k;advance=k;
     pattern_addr=limit-1;#1;if(req!==1 || rom_addr!==limit-9)$fatal(1,"CHR plane");
     pattern_addr=limit;#1;if(req!==0)$fatal(1,"CHR overrun");
     pattern_addr='h220000;#1;if(req!==(limit>'h220000))$fatal(1,"CHR bit 17");
     pattern=0;advance=0;
    end
    packet('h64,n,pass==0);repeat(5)@(negedge clk);
    if(source!==0 || running!==0 || spi_failed || failed)$fatal(1,"STOP");
   end
   packet('h63,n,0);
   if(!spi_failed || running || source)$fatal(1,"unverified restart");
  end
  $display("PASS dual-clock geometry 45 starts 45 retained resumes 45 revoked restarts");$finish;
 end
endmodule"""
    spi.run('boundary',board,'boundary_tb',tb,
            'nes_domain_reset124 nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi '
            'nes_source_epoch207 nes_spi_boot nes_rom_service',OUT=root)
    print('PASS boundary',flush=True)
