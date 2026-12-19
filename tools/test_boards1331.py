# SPDX-License-Identifier: MIT
"""Capture the first full raster after reset without importing an NMI state."""
import shutil
import sys
from prepare_boards1331 import OUT,TREE,LARGE,SMALL
from play_boards1331 import GAMES,CARTS,rom
from test_boards1311 import change
from test_cart1102 import run,seed
from test_boards1311 import geometry_cases
from play_boards1331 import CAP
import test_cart1115 as world
import json
import traceback
import loader_cart1102 as spi


def cold(root,key):
    name,crc=GAMES[key]
    cfg=f".tv_small(1'b{int(name=='m4tv')}),"
    def adapt(tb):
        tb=change(tb,'nes_probe core(', 'nes_probe core('+cfg)
        tb=change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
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
    spi.run('replay-1331-'+key,root/TREE,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=root,pins=root/(key+'-pins.txt'))
    print('PASS cold',key,flush=True)



def guards(root):
    board=root/TREE
    for name,cart in CARTS.items():
        small=int(name=='m4tv')
        def transfer(tb):
            return geometry_cases(tb,small,prefix='tv',family='c6')
        spi.loader(TREE,OUT=root,CARTS={TREE:cart},adapt=transfer)
        for f in root.glob('loader-'+TREE+'-*.log'):
            shutil.copyfile(f,root/f.name.replace(TREE,name))
        top='cart1105_tb'
        tb=(spi.TESTS/'cart1105_tb.sv').read_text().replace('@P@',str(CARTS[name][1])).replace('@C@',str(CARTS[name][2]))
        tb=add_masks(tb,name)
        tb=tb.replace("a10!==1)$fatal(1,\"horizontal reset", "a10!==0)$fatal(1,\"vertical reset")
        tb=tb.replace("   write_reg('ha001,'h80);",'''   for(int step=0;step<3;step++)begin
    if(step)write_reg('ha000,step==1);
    for(int page=0;page<4;page++)begin
     ppu='h2000+page*1024;#2;
     if(a10!==(step==1?page[1]:page[0]))$fatal(1,"MMC3 page");
    end
   end
   write_reg('ha001,'h80);''')
        tb=tb.replace("   write_reg('ha001,'h80);",f'''   for(int swap=0;swap<2;swap++)begin
    for(int i=0;i<64;i++)begin
     write_reg('h8000,6+64*swap);write_reg('h8001,i);
     addr=swap?'hc000:'h8000;#2;
     if(prg!==((i<<13)&{2**CARTS[name][1]-1}))$fatal(1,"switchable bank");
     addr=swap?'h8000:'hc000;#2;
     if(prg!=={2**CARTS[name][1]-16384})$fatal(1,"second last bank");
     addr='hffff;#2;
     if(prg!=={2**CARTS[name][1]-1})$fatal(1,"last bank");
    end
   end
   write_reg('ha001,'h80);''')
        units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'
        units+=(board/'cart_nrom.sv').read_text()+'\n'
        spi.run('registers-'+name,board,top,units+tb,'',OUT=root)

def play(root,key,*,start=False,control=False,extra=False):
    name,crc=GAMES[key]
    cfg=f".tv_small(1'b{int(name=='m4tv')}),"
    def adapt(tb):
        tb=change(tb,'nes_probe core(', 'nes_probe core('+cfg)
        return change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
    def scene(k):
        data=seed(k,OUT=CAP/'start' if start else CAP/'extra' if extra else CAP)
        assert data[40]&16
        data[20]&=~8
        return data
    carts={TREE:CARTS[name]}
    games={key:(TREE,crc)}
    if control:
        if not (root/TREE).exists():shutil.copytree(SMALL if name=='m4tv' else LARGE,root/TREE)
        adapt=None
    run(key,OUT=root,GAMES=games,CARTS=carts,seed=scene,rom=rom,adapt=adapt,record_trace=True,
        pins_only=start or control or extra,buttons=0 if start else None)
    if start or control or extra:
        world.display(key,OUT=root,GAMES=games,edition=1331)
        print('PASS pins',root.name,key,flush=True)
        return
    spi.checkpoint(OUT=root,CARTS=carts,cart_name=TREE,scene=key)
    for f in root.glob('checkpoint-*.log'):
        shutil.copyfile(f,root/(key+'-'+f.name))
    world.display(key,OUT=root,GAMES=games,edition=1331)
    print('PASS',key,flush=True)


def add_masks(tb,name):
    _,p,c,_=CARTS[name]
    return change(tb,'cart_top dut(',f"cart_top dut(.prg_mask(21'h{(1<<p)-1:x}),.chr_mask(20'h{(1<<c)-1:x}),")


def stream(root,game,legacy=False):
    name=GAMES[game][0]
    board=(SMALL if name=='m4tv' else LARGE) if legacy else root/TREE
    report=json.loads((OUT/'streams/report.json').read_bytes())[game]
    tb=(spi.TESTS/'cart1105_tb.sv').read_text().split(' initial begin')[0]
    if not legacy:tb=add_masks(tb,name)
    tb+="""
 int fd,a,v,n,frames=0,writes=0;
 initial begin
  tick();reset=0;tick();
  fd=$fopen("pins.txt","r");
  if(!fd)$fatal(1,"open");
  while(!$feof(fd))begin
   n=$fscanf(fd,"%d",a);
   if(n==1)begin
    if(a!=0)begin
     if($fscanf(fd,"%d",v)!=1)$fatal(1,"short write");
     write_reg(a,v);writes++;
    end else begin
     for(int k=0;k<12;k++)begin
      if($fscanf(fd,"%d",v)!=1)$fatal(1,"short frame");
      if(k<4)begin
       addr='h8000+k*8192;#1;
       if(prg!==(v<<13))$fatal(1,"PRG %d/%d actual %h expected %d",frames,k,prg,v);
      end else begin
       ppu=(k-4)*1024;#1;
       if(chr!==('h200000+(v<<10)) || hint!==chr)$fatal(1,"CHR %d/%d actual %h expected %d",frames,k,chr,v);
      end
     end
     frames++;
    end
   end else if(!$feof(fd))$fatal(1,"partial vector");
  end
  $display("PASS MMC3 stream frames=%0d writes=%0d",frames,writes);$finish;
 end
endmodule"""
    units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(board/'cart_nrom.sv').read_text()+'\n'
    log=spi.run(('old-stream-' if legacy else 'stream-')+game,board,'cart1105_tb',units+tb,'',OUT=root,pins=OUT/'streams'/(game+'.txt'))
    assert f"PASS MMC3 stream frames=7212 writes={report['writes']}" in log
    print('PASS stream',game,flush=True)


def addresses(root):
    # Drive the combinational address cones only. BEGIN, pin timing and STOP
    # are exercised separately in the loader and boundary benches.
    tb="""module addresses;
 bit small_rom;
 bit [19:0] offset;
 bit [21:0] expected,pins;
 wire [19:0] response;
 nes_rom_boot dut(.tv_small(small_rom),.check_address(offset),.check_response_address(response));
 initial begin
  force dut.loader.loaded_bytes=offset;
  force dut.check_pins=pins;
  for(int bits=16;bits<=17;bits++)begin
   small_rom=bits==16;
   for(int i=0;i<(2<<bits);i++)begin
    offset=i;
    expected=i<(1<<bits) ? i : 'h200000+i-(1<<bits);
    pins=expected[21] ? {expected[21:4],expected[2:0],expected[3]} : expected;
    #1;
    if(dut.address_valid!==1 || dut.physical_check_address!==expected ||
       dut.loader.byte_address!==expected || response!==offset ||
       (small_rom && dut.loader.byte_address[16]!==0))$fatal(1,"layout %d %h",bits,i);
   end
   offset=2<<bits;#1;if(dut.address_valid!==0)$fatal(1,"overrun");
  end
  $display("PASS 393216 loader and independent readback offsets");$finish;
 end
endmodule"""
    spi.run('addresses',root/TREE,'addresses',tb,
            'nes_domain_reset124 nes_rom_loader nes_rom_physical nes_rom_boot',OUT=root)


def boundary(root):
    """Exercise real BEGIN and STOP across the unrelated memory and NES clocks."""
    board=root/TREE
    live=(board/'nes_live_joint.sv').read_text()
    sync=live[live.index(' wire tv_mem;'):live.index(' nes_probe dut(.*);')]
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
  .tv_small(tv_mem),.load_ready(ready),
  .loaded(loaded),.run_enable(running),.boot_fault(failed),.spi_fault(spi_failed),
  .source_ready204(source),.source_epoch204(epoch),.loaded_bytes(count),
  .rom_request(1'b0),.rom_address(22'b0));
 // Hold the backend idle between the address probes. Sample before the next edge.
 nes_rom_early service(.tv_small(tv_small),.clk(clk),.reset(!source),
  .rom_ready(1'b1),.rom_response(1'b0),.rom_error(1'b0),.rom_request(req),.rom_address(rom_addr),
  .cpu_address_valid(1'b1),.cpumem_read(1'b1),.cpumem_addr(address),.cpu_sample(1'b0),
  .ppu_address_valid(pattern),.ppumem_read(pattern),.ppumem_addr(pattern_addr),
  .ppu_sample(1'b0),.ppu_prefetch_valid(advance),.ppu_prefetch_address(pattern_addr));
 always @(posedge clk) if(source && (!running || !loaded || failed || spi_failed ||
    tv_mem!==tv_small ||
    count!==(tv_small ? 20'h20000 : 20'h40000)))$fatal(1,"unsafe admission");
 int n,id,arg,limit;
 initial begin
  address='h380000;
  for(int phase=0;phase<9;phase++)for(int m=0;m<2;m++)begin
   reset=1;repeat(8)@(negedge clk);#(phase*5+1);reset=0;
   repeat(5)@(negedge mem);
   id='h89;
   n=m ? 'h20000 : 'h40000;
   limit=m ? 'h210000 : 'h220000;
   arg=67 | (m<<2);
   packet('h60,0,arg);packet('h62,n,0);
   if(source!==0 || running!==0 || loaded!==1 || count!==n)$fatal(1,"before start");
   for(int pass=0;pass<2;pass++)begin
    packet('h63,n,0);packet('h65,0,0);
    if(rx[1]!==id[7:0] || source!==1 || epoch!==1 || tv_small!==m[0])$fatal(1,"profile %d/%d",m,phase);
    @(negedge clk);
    address=n/2-1;#1;if(req!==1 || rom_addr!==n/2-1)$fatal(1,"PRG");
    address=n/2;#1;if(req!==0)$fatal(1,"PRG overrun");
    address='h380000;#1;if(req!==0)$fatal(1,"RAM");
    for(int k=0;k<2;k++)begin
     pattern=!k;advance=k;
     pattern_addr=limit-1;#1;if(req!==1 || rom_addr!==limit-9)$fatal(1,"CHR plane");
     pattern_addr=limit;#1;if(req!==0)$fatal(1,"CHR overrun");
     pattern_addr='h210000;#1;if(req!==!m)$fatal(1,"CHR bit 16");
     pattern=0;advance=0;
    end
    packet('h64,n,pass==0);repeat(5)@(negedge clk);
    if(source!==0 || running!==0 || spi_failed || failed)$fatal(1,"STOP");
   end
   packet('h63,n,0);
   if(!spi_failed || running || source)$fatal(1,"unverified restart");
  end
  $display("PASS dual-clock geometry 18 starts 18 retained resumes 18 revoked restarts");$finish;
 end
endmodule"""
    spi.run('boundary',board,'boundary_tb',tb,
            'nes_domain_reset124 nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi '
            'nes_source_epoch207 nes_spi_boot nes_rom_service',OUT=root)
    print('PASS boundary',flush=True)


if __name__=='__main__':
    base=OUT/sys.argv[1]
    errors=[]
    for case in sys.argv[2:] or ['guards','boundary',*GAMES,'streams','old-streams',*('start-'+k for k in GAMES)]:
        try:
            if case=='guards':guards(base)
            elif case=='addresses':addresses(base)
            elif case=='boundary':boundary(base)
            elif case=='streams':
                for game in GAMES:stream(base,game)
            elif case=='old-streams':
                for game in GAMES:stream(base,game,True)
            elif case.startswith(('control-','start-','extra-')):
                intro=case.startswith(('start-','control-start-'))
                key=case.split('-')[-1]
                control=case.startswith('control-')
                extra=case.startswith(('extra-','control-extra-'))
                root=base/(case if control else 'extra' if extra else 'start')
                if not control and not (root/TREE).exists():shutil.copytree(base/TREE,root/TREE)
                play(root,key,start=intro,control=control,extra=extra)
            elif case.startswith('cold-'):
                root=base/'cold'
                if not (root/TREE).exists():shutil.copytree(base/TREE,root/TREE)
                cold(root,case[5:])
            else:play(base,case)
        except Exception:
            traceback.print_exc()
            errors.append(case)
    if errors:raise RuntimeError(errors)
