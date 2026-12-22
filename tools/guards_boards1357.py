# SPDX-License-Identifier: MIT
"""Exercise the combined Bandai loader, mapping and configuration crossings."""
import test_boards1347 as prior
from test_boards1357 import CARTS,change
from prepare_boards1357 import TREE,MODES
from diff_boards1355 import boot
import loader_cart1102 as spi


def loader(root,name):
    def adapt(tb):
        tb=change(tb,'k!=66 && k!=67 && k!=70 && k!=71 ',
                  ' && '.join(f'k!={m+i}' for m in MODES.values() for i in (0,1)))
        tb=change(tb,"8'hd9","8'hdb")
        tb=tb.replace('top.control.vrc_bound','top.control.fcg_bound')
        expected={'fcgx':0,'fcg':1,'b16e':2,'b159x':6,'b159':7}[name]
        select="{top.band159,top.fcg_eeprom,top.fcg_small}"
        tb=tb.replace(f"top.vrc_small!==(({MODES[name]}&4)!=0)",f"{select}!==3'd{expected}")
        # A different but also legal configuration must be refused.
        tb=tb.replace(f"({MODES[name]}^4)",str(66 if MODES[name]!=66 else 70))
        assert tb.count(select)==2 and 'vrc_' not in tb
        tb=change(tb,'   corrupt=0;',"""   corrupt=0;
   if(!fast)for(int k=0;k<24;k++)begin
    restart();packet('h60,1<<k,MODE);
    if(spi_failed!==1 || top.control.fcg_bound || running)$fatal(1,"nonzero BEGIN");
   end""".replace('MODE',str(MODES[name])))
        tb=change(tb,'#120;ss=1;#180;',"""#120;ss=1;#180;
  if(top.control.offset!==addr[23:0] || top.control.offset_nonzero!==(addr!=0))
   $fatal(1,"offset %h actual %h",addr,top.control.offset);""")
        return tb.replace('PASS 1355','PASS 1357')
    boot(root,name,tree=TREE,carts=CARTS,begin=MODES[name],adapt=adapt)


def addresses(root):
    # Exercise every logical address, not only each power-of-two boundary.
    tb="""module addresses;
 bit band159,fcg_small;
 bit [19:0] offset;
 bit [21:0] expected,pins;
 wire [19:0] response;
 nes_rom_boot dut(.band159(band159),.fcg_small(fcg_small),.check_address(offset),.check_response_address(response));
 integer p,n,cases=0;
 initial begin
  force dut.loader.loaded_bytes=offset;
  force dut.check_pins=pins;
  for(int mode=0;mode<3;mode++)begin
   band159=mode==2;
   fcg_small=mode!=1;
   p=mode==0 ? 131072 : 262144;
   n=p+(fcg_small ? 131072 : 262144);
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
  $display("PASS Bandai %0d loader and independent readback offsets",cases);$finish;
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
    tb=change(tb,".mc_small(1'bSMALL)",f".band159(1'b{int(name.startswith('b159'))}),.fcg_small(1'b{int(c==17)})")
    tb=change(tb,'   if(ready!==1 || count!==i || fault)',"""   if(i[15:0]>=16 && i[15:0]<65520)continue;
   if(i[15:0]==65520)begin dut.loaded_bytes=i;tick();end
   if(ready!==1 || count!==i || fault)""")
    tb=change(tb,'  end_load=1;',"""  if(ready!==0 || count!=="""+str(size)+""")$fatal(1,"trailing byte");
  end_load=1;""")
    tb=change(tb,f"PASS {size} writes",f"PASS {32*(size//65536)} boundary writes")
    spi.run('writes-'+name,root/TREE,'full_load_tb',tb,'nes_rom_loader',OUT=root)


def check(root):
    for name in MODES:
        loader(root,name)
        write_edges(root,name)
        print('PASS boot',name,flush=True)
    addresses(root)
    boundary(root)
    padding(root)


def boundary(root):
    """Exercise real BEGIN and STOP across the unrelated memory and NES clocks."""
    board=root/TREE
    live=(board/'nes_live_joint.sv').read_text()
    sync=live[live.index(' wire band_mem,ee_mem,fcg_mem;'):live.index(' nes_probe dut(.*);')]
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
  .band159(band_mem),.fcg_small(fcg_mem),.fcg_eeprom(ee_mem),.load_ready(ready),
  .loaded(loaded),.run_enable(running),.boot_fault(failed),.spi_fault(spi_failed),
  .source_ready204(source),.source_epoch204(epoch),.loaded_bytes(count),
  .rom_request(1'b0),.rom_address(22'b0));
 // Hold the backend idle between the address probes. Sample before the next edge.
 nes_rom_early service(.band159(band159),.fcg_small(fcg_small),.clk(clk),.reset(!source),
  .rom_ready(1'b1),.rom_response(1'b0),.rom_error(1'b0),.rom_request(req),.rom_address(rom_addr),
  .cpu_address_valid(1'b1),.cpumem_read(1'b1),.cpumem_addr(address),.cpu_sample(1'b0),
  .ppu_address_valid(pattern),.ppumem_read(pattern),.ppumem_addr(pattern_addr),
  .ppu_sample(1'b0),.ppu_prefetch_valid(advance),.ppu_prefetch_address(pattern_addr));
 int n,id,arg,limit,prg;
 always @(posedge clk) if(source && (!running || !loaded || failed || spi_failed ||
    {band_mem,ee_mem,fcg_mem}!=={band159,fcg_eeprom,fcg_small} ||
    count!==n))$fatal(1,"unsafe admission");
 initial begin
  address='h380000;
  for(int phase=0;phase<9;phase++)for(int m=0;m<5;m++)begin
   reset=1;repeat(8)@(negedge clk);#(phase*5+1);reset=0;
   repeat(5)@(negedge mem);
   case(m)
    0: begin id='hab;prg='h40000;limit='h240000;arg=67;end
    1: begin id='hac;prg='h20000;limit='h220000;arg=71;end
    2: begin id='haa;prg='h40000;limit='h240000;arg=75;end
    3: begin id='ha9;prg='h40000;limit='h240000;arg=83;end
    4: begin id='ha9;prg='h40000;limit='h220000;arg=87;end
   endcase
   n=prg+limit-'h200000;
   packet('h60,0,arg);packet('h62,n,0);
   if(source!==0 || running!==0 || loaded!==1 || count!==n)$fatal(1,"before start");
   for(int pass=0;pass<2;pass++)begin
    packet('h63,n,0);packet('h65,0,0);
    if(rx[1]!==id[7:0] || source!==1 || epoch!==1 || {band159,fcg_eeprom,fcg_small}!=={arg[4],|arg[4:3],arg[2]})$fatal(1,"profile %d/%d",m,phase);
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

def padding(root):
    """A full checkpoint writes the padded part too. It must never wrap onto the EEPROM."""
    tb="""module padding_tb;
 bit clk,reset,paused=1,band159,we,re;
 bit [24:0] a;
 bit [7:0] din;
 wire [7:0] dout;
 wire valid,accepted,done;
 always #5 clk=!clk;
 nes_checkpoint_memory #(.CHR_RAM(0)) dut(.clk(clk),.reset(reset),.paused(paused),.band159(band159),
   .state_read(re),.state_write(we),.state_address(a),.state_wdata(din),
   .state_rdata(dout),.state_accepted(accepted),.state_rvalid(valid),.init_done(done),
   .cpumem_addr(25'd0),.ppumem_addr(22'd0),.cpumem_write(1'b0),.ppumem_write(1'b0));
 int n;
 initial begin
  for(int mode=0;mode<3;mode++)begin
   reset=1;band159=mode!=1;n=band159 ? 128 : 256;
   repeat(3)@(negedge clk);reset=0;
   repeat(2050)@(negedge clk);
   if(!done)$fatal(1,"scrub");
   for(int pass=0;pass<3;pass++)begin
    we=pass==1;re=!we;
    for(int i=0;i<8192;i++)begin
     a='h3c0000+i;
     din=(i<n ? i^'ha5 : ~(i^'ha5));
     #1;if(accepted!==1)$fatal(1,"service %d",i);
     @(negedge clk);
     if(valid!==re || (re && dout!==(pass==0 || i>=n ? 8'd0 : i[7:0]^8'ha5)))
        $fatal(1,"EEPROM %d pass %d offset %h value %h",n,pass,i,dout);
    end
    we=0;re=0;
   end
  end
  $display("PASS EEPROM 128-256-128 cold clear and 8192 byte padding isolation");$finish;
 end
endmodule"""
    spi.run('padding',root/TREE,'padding_tb',tb,
            'nes_native_ciram165 nes_local_memory nes_checkpoint_memory',OUT=root)
    print('PASS padding',flush=True)
