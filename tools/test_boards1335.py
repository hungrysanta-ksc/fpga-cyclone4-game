# SPDX-License-Identifier: MIT
"""Check three MMC3 layouts against fixed and previously merged controls."""
import shutil
import sys
from prepare_boards1335 import OUT,TREE,VERTICAL,HORIZONTAL
from play_boards1335 import GAMES,CARTS,rom
from test_boards1311 import change
from test_cart1102 import run,seed
from test_boards1311 import geometry_cases
from play_boards1335 import CAP
import test_cart1115 as world
import json
import traceback
import loader_cart1102 as spi


def config(tb,name,legacy=False):
    if legacy and name=='m4sh':return tb
    cfg=f".tv_small(1'b{int(name=='m4tv')}),"
    tb=change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
    if not legacy:cfg+=f".tv_horizontal(1'b{int(name=='m4sh')}),"
    return change(tb,'nes_probe core(', 'nes_probe core('+cfg)


def guards(root):
    board=root/TREE
    for name,cart in CARTS.items():
        small=int(name=='m4tv')
        def transfer(tb):
            tb=geometry_cases(tb,small,prefix='tv',family='ca')
            if name=='m4sh':
                tb=change(tb,'   restart();packet(\'h65,0,0);',"""   for(int cmd=0;cmd<256;cmd++)begin
    restart();packet(cmd,0,0);
   end
   if(prefix_checks!=256)$fatal(1,"incomplete command coverage");
   $display("PASS 256 SPI snapshot selects");
   restart();packet('h65,0,0);""")
                tb=change(tb,' bit inject=0;',""" int prefix_checks=0;
 always @(posedge clk)if(!reset && !endpoint.ss_sync[1] && endpoint.sck_sync[1] &&
      !endpoint.sck_previous && endpoint.byte_last && endpoint.byte_count==0)begin
   if((endpoint.prefix_6a && !endpoint.mosi_sync[1])!==(endpoint.incoming==8'h6a))
     $fatal(1,"incorrect SPI snapshot");
   prefix_checks++;
 end
 bit inject=0;""")
            # The third value is valid horizontal. Only 11 is reserved.
            tb=change(tb,f"packet('h60,0,{74+4*small});", "packet('h60,0,78);")
            if name=='m4sh':
                tb=change(tb,"packet('h60,0,66","packet('h60,0,74")
                tb=change(tb,"packet('h60,0,67","packet('h60,0,75")
            tb=change(tb,'   inject=1;',f"""   // Withdraw the grant or assert STOP before PSRAM launch.
   for(int cancel=0;cancel<2;cancel++)begin
   fork
     packet('h67,0,0);
     begin
       for(int i=0;i<6000 && !boot.checked_launch;i++)@(negedge clk);
       if(!boot.checked_launch)$fatal(1,"missing checked launch");
       if(cancel)force stop=1;
       else force check_enable=0;
       repeat(32)begin
         @(negedge clk);
         if(!oe || check_response || running)$fatal(1,"cancelled read");
       end
       if(cancel)release stop;
       else release check_enable;
     end
   join
   restart();packet('h60,0,{75 if name=='m4sh' else 67+4*small});packet('h62,n,0);packet('h66,0,0);
   end
   $display("PASS checked launch cancellation by grant and STOP");
   inject=1;""")
            return change(tb,'if(!ready || tv_small',f"if(endpoint.tv_horizontal!==1'b{int(name=='m4sh')} || !ready || tv_small")
        spi.loader(TREE,OUT=root,CARTS={TREE:cart},adapt=transfer)
        for f in root.glob('loader-'+TREE+'-*.log'):
            shutil.copyfile(f,root/f.name.replace(TREE,name))
        top='cart1105_tb'
        tb=(spi.TESTS/'cart1105_tb.sv').read_text().replace('@P@',str(CARTS[name][1])).replace('@C@',str(CARTS[name][2]))
        tb=add_masks(tb,name)
        if name!='m4sh':tb=tb.replace("a10!==1)$fatal(1,\"horizontal reset", "a10!==0)$fatal(1,\"vertical reset")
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
    run(key,OUT=root,GAMES={key:(tree,crc)},CARTS={tree:CARTS[name]},seed=lambda _:bytes(21264),
        rom=rom,adapt=adapt,boot_only=True,buttons=0)
    print('PASS cold',key,flush=True)


def play(root,key,control=False,extra=False):
    if extra:
        shutil.copytree(root/TREE,root/'extra'/TREE,dirs_exist_ok=True)
        root=root/'extra'
    name,crc=GAMES[key]
    def scene(k):
        data=seed(k,OUT=CAP/'extra' if extra else CAP)
        assert data[40]&16
        data[20]&=~8
        return data
    carts={TREE:CARTS[name]}
    games={key:(TREE,crc)}
    if control:
        root=root/'reference'
        if not (root/TREE).exists():shutil.copytree(HORIZONTAL,root/TREE)
        assert name=='m4sh'
    run(key,OUT=root,GAMES=games,CARTS=carts,seed=scene,rom=rom,
        adapt=lambda tb:config(tb,name,control),record_trace=True,pins_only=control or extra)
    if not control and not extra:
        spi.checkpoint(OUT=root,CARTS=carts,cart_name=TREE,scene=key)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(key+'-'+f.name))
    world.display(key,OUT=root,GAMES=games,edition=1335)
    print('PASS',root.name,key,flush=True)


def add_masks(tb,name):
    _,p,c,_=CARTS[name]
    return change(tb,'cart_top dut(',f"cart_top dut(.flags(64'd{4 if name=='m4sh' else 16388}),.prg_mask(21'h{(1<<p)-1:x}),.chr_mask(20'h{(1<<c)-1:x}),")


def stream(root,game,legacy=False):
    name=GAMES[game][0]
    board=(HORIZONTAL if name=='m4sh' else VERTICAL) if legacy else root/TREE
    report=json.loads((OUT/'streams/report.json').read_bytes())[game]
    tb=(spi.TESTS/'cart1105_tb.sv').read_text().split(' initial begin')[0]
    tb=add_masks(tb,name)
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
    sync=live[live.index(' wire tv_mem,'):live.index(' nes_probe dut(.*);')]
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
  .tv_horizontal(tv_h_mem),.tv_small(tv_mem),.load_ready(ready),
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
    tv_mem!==tv_small || tv_h_mem!==tv_horizontal ||
    count!==(tv_small ? 20'h20000 : 20'h40000)))$fatal(1,"unsafe admission");
 int n,id,arg,limit;
 initial begin
  address='h380000;
  for(int phase=0;phase<9;phase++)for(int m=0;m<3;m++)begin
   reset=1;repeat(8)@(negedge clk);#(phase*5+1);reset=0;
   repeat(5)@(negedge mem);
   id=m==2 ? 'h96 : 'h89;
   n=m[0] ? 'h20000 : 'h40000;
   limit=m[0] ? 'h210000 : 'h220000;
   arg=67 | (m<<2);
   packet('h60,0,arg);packet('h62,n,0);
   if(source!==0 || running!==0 || loaded!==1 || count!==n)$fatal(1,"before start");
   for(int pass=0;pass<2;pass++)begin
    packet('h63,n,0);packet('h65,0,0);
    if(rx[1]!==id[7:0] || source!==1 || epoch!==1 || tv_horizontal!==m[1] || tv_small!==m[0])$fatal(1,"profile %d/%d",m,phase);
    @(negedge clk);
    address=n/2-1;#1;if(req!==1 || rom_addr!==n/2-1)$fatal(1,"PRG");
    address=n/2;#1;if(req!==0)$fatal(1,"PRG overrun");
    address='h380000;#1;if(req!==0)$fatal(1,"RAM");
    for(int k=0;k<2;k++)begin
     pattern=!k;advance=k;
     pattern_addr=limit-1;#1;if(req!==1 || rom_addr!==limit-9)$fatal(1,"CHR plane");
     pattern_addr=limit;#1;if(req!==0)$fatal(1,"CHR overrun");
     pattern_addr='h210000;#1;if(req!==!m[0])$fatal(1,"CHR bit 16");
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
    base=OUT/sys.argv[1]
    errors=[]
    for case in sys.argv[2:]:
        try:
            if case=='guards':guards(base)
            elif case=='addresses':addresses(base)
            elif case=='boundary':boundary(base)
            elif case=='streams':
                for game in GAMES:stream(base,game)
                stream(base,'gargoyle',True)
            elif case=='cold':
                for key in GAMES:cold(base,key)
            elif case=='extracup':play(base,'cup',extra=True)
            elif case=='control':play(base,'gargoyle',True)
            else:play(base,case)
        except Exception:
            traceback.print_exc()
            errors.append(case)
    if errors:raise RuntimeError(errors)
