# SPDX-License-Identifier: MIT
from prepare_boards1359 import TREE,MODES
from play_boards1359 import CARTS
from test_boards1311 import change
import test_boards1347 as prior
import loader_cart1102 as spi


def addresses(root):
    # Exercise every logical address, not only each power-of-two boundary.
    tb="""module addresses;
 bit mz_ext,mz_small;
 bit [21:0] offset;
 bit [21:0] expected,pins;
 wire [21:0] response;
 nes_rom_boot dut(.mz_ext(mz_ext),.short_prg(mz_small),.check_address(offset),.check_response_address(response));
 integer p,n,cases=0;
 initial begin
  force dut.loader.loaded_bytes=offset;
  force dut.check_pins=pins;
  for(int mode=0;mode<4;mode++)begin
   mz_ext=mode[1];mz_small=mode[0];
   p=mz_ext ? (mz_small ? 524288 : 1048576) : (mz_small ? 262144 : 524288);
   n=p+(mz_ext ? 1048576 : mz_small ? 131072 : 524288);
   for(int i=0;i<n;i++)begin
    offset=i;
    expected=i<p ? i : 'h200000+i-p;
    pins=expected[21] ? {expected[21:4],expected[2:0],expected[3]} : expected;
    #1;
    if(dut.address_valid!==1 || dut.physical_check_address!==expected ||
       dut.loader.byte_address!==expected || response!==offset ||
       dut.loader.total!==n)$fatal(1,"layout %d %h",mode,i);
    cases++;
   end
   offset=n;#1;if(dut.address_valid!==0)$fatal(1,"overrun");
  end
  $display("PASS MMC5 %0d loader and independent readback offsets",cases);$finish;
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
    tb=change(tb,'wire [19:0] count;', 'wire [21:0] count;')
    tb=change(tb,".mc_small(1'bSMALL)",f".mz_ext(1'b{int(c==20)}),.short_prg(1'b{int(bool(MODES[name]&4))})")
    tb=change(tb,'   if(ready!==1 || count!==i || fault)',"""   if(i[15:0]>=16 && i[15:0]<65520)continue;
   if(i[15:0]==65520)begin dut.loaded_bytes=i;tick();end
   if(ready!==1 || count!==i || fault)""")
    tb=change(tb,'  end_load=1;',"""  if(ready!==0 || count!=="""+str(size)+""")$fatal(1,"trailing byte");
  end_load=1;""")
    tb=change(tb,f"PASS {size} writes",f"PASS {32*(size//65536)} boundary writes")
    spi.run('writes-'+name,root/TREE,'full_load_tb',tb,'nes_rom_loader',OUT=root)


def check(root):
    for name in MODES:
        write_edges(root,name)
        print('PASS writes',name,flush=True)
    addresses(root)
    boundary(root)
    from diff_boards1359 import compare
    for name in ("m5r","ex5w"):compare(root,name)


def boundary(root):
    """Exercise real BEGIN and STOP across the unrelated memory and NES clocks."""
    board=root/TREE
    live=(board/'nes_live_joint.sv').read_text()
    sync=live[live.index(' wire ext_mem,mz_mem;'):live.index(' nes_probe dut(.*);')]
    common=(spi.TESTS/'namco1099_loader.sv').read_text()
    packet=common[common.index(' byte rx[8]'):common.index(' task automatic status')]
    tb="""`timescale 1ns/1ps
module boundary_tb;
 bit mem=0,clk=0,reset=1,ss=1,sck=0,mosi=0;
 always #2.976 mem=!mem;
 always #22.718 clk=!clk;
 wire miso,ready,loaded,running,failed,spi_failed,source;
 wire [21:0] count;
 wire [31:0] epoch;
 wire req;
 wire [21:0] rom_addr;
 bit [24:0] address;
 bit [21:0] pattern_addr;
 bit pattern,advance;
 """+sync+packet+"""
 nes_spi_boot dut(.mem_clk(mem),.clk(clk),.reset(reset),.read_reset(!running),
  .source_local_reset207(!running),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.spi_miso(miso),
  .mz_ext(ext_mem),.mz_small(mz_mem),.load_ready(ready),
  .loaded(loaded),.run_enable(running),.boot_fault(failed),.spi_fault(spi_failed),
  .source_ready204(source),.source_epoch204(epoch),.loaded_bytes(count),
  .rom_request(1'b0),.rom_address(22'b0));
 // Hold the backend idle between the address probes. Sample before the next edge.
 nes_rom_early service(.mz_ext(mz_ext),.clk(clk),.reset(!source),
  .rom_ready(1'b1),.rom_response(1'b0),.rom_error(1'b0),.rom_request(req),.rom_address(rom_addr),
  .cpu_address_valid(1'b1),.cpumem_read(1'b1),.cpumem_addr({address[24:20],address[19] && !(mz_ext && mz_small),address[18:0]}),.cpu_sample(1'b0),
  .ppu_address_valid(pattern),.ppumem_read(pattern),.ppumem_addr(pattern_addr),
  .ppu_sample(1'b0),.ppu_prefetch_valid(advance),.ppu_prefetch_address(pattern_addr));
 int n,id,arg,limit,prg;
 always @(posedge clk) if(source && (!running || !loaded || failed || spi_failed ||
    {ext_mem,mz_mem}!=={mz_ext,mz_small} ||
    count!==n))$fatal(1,"unsafe admission");
 initial begin
  address='h380000;
  for(int phase=0;phase<9;phase++)for(int m=0;m<4;m++)begin
   reset=1;repeat(8)@(negedge clk);#(phase*5+1);reset=0;
   repeat(5)@(negedge mem);
   case(m)
    0: begin id='h90;prg='h100000;limit='h300000;arg=3;end
    1: begin id='h90;prg='h80000;limit='h300000;arg=7;end
    2: begin id='hb7;prg='h80000;limit='h280000;arg=67;end
    3: begin id='h9c;prg='h40000;limit='h220000;arg=71;end
   endcase
   n=prg+limit-'h200000;
   packet('h60,0,arg);packet('h62,n,0);
   if(source!==0 || running!==0 || loaded!==1 || count!==n)$fatal(1,"before start");
   for(int pass=0;pass<2;pass++)begin
    packet('h63,n,0);packet('h65,0,0);
    if(rx[1]!==id[7:0] || source!==1 || epoch!==1 || {mz_ext,mz_small}!=={~arg[6],arg[2]})$fatal(1,"profile %d/%d",m,phase);
    @(negedge clk);
    address=prg-1;#1;if(req!==1 || rom_addr!==prg-1)$fatal(1,"PRG");
    if(m==1)begin
     address='hfffff;#1;if(req!==1 || rom_addr!==prg-1)$fatal(1,"PRG mirror");
    end
    address='h100000;#1;if(req!==0)$fatal(1,"PRG overrun");
    address='h380000;#1;if(req!==0)$fatal(1,"RAM");
    for(int k=0;k<2;k++)begin
     pattern=!k;advance=k;
     pattern_addr=limit-1;#1;if(req!==1 || rom_addr!==limit-1)$fatal(1,"CHR plane %h",rom_addr);
     pattern_addr='h300000;#1;if(req!==0)$fatal(1,"CHR overrun");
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
