# SPDX-License-Identifier: MIT
"""Drive the fitted MMC1 RTL with the same NMI scenes as the two original boards."""
import sys
import shutil
from unittest.mock import patch
from prepare_boards1329 import OUT,TREE,LARGE
from play_boards1329 import GAMES,CARTS,SCENES,CAP,YOSHI,OLD,rom
import test_cart1115 as world
import test_cart1128 as dream
import test_cart1146 as yoshi
import loader_cart1102 as spi
from test_cart1102 import seed,run
from test_boards1311 import change,geometry_cases


def guards(root,*,registers_only=False):
    board=root/TREE
    for name,cart in CARTS.items():
        small=int(name=='ser32')
        def transfer(tb):
            return geometry_cases(tb,small,prefix='s1',family='c5')
        if not registers_only:
            spi.loader(TREE,OUT=root,CARTS={TREE:cart},adapt=transfer)
            for f in root.glob('loader-'+TREE+'-*.log'):
                shutil.copyfile(f,root/f.name.replace(TREE,name))
        tb=(spi.TESTS/'cart1104_tb.sv').read_text().replace('@MMC1@','1')
        tb=change(tb,'cart_top dut(',f"cart_top dut(.chr_mask(20'h{(1<<cart[2])-1:x}),")
        if small:
            tb=change(tb,'4096*(mode?(k?31-i:i):((i&30)+k))','4096*((mode?(k?31-i:i):((i&30)+k))&7)')
            tb=change(tb,"hint!=='h210000","hint!=='h200000")
        tb=change(tb,"   addr='hffff;","""   for(int mode=0;mode<4;mode++)begin
    shift5('h8000,12+mode);
    for(int page=0;page<4;page++)begin
     ppu='h2000+page*1024;#2;
     if(a10!==(mode==3?page[1]:mode==2?page[0]:mode[0]))$fatal(1,"MMC1 page");
    end
   end
   addr='hffff;""")
        tb=change(tb,'   $display("PASS MMC1',"""   tick();
   for(int pass=0;pass<3;pass++)begin
    shift5('he000,pass==1 ? 16 : 0);
    for(int k=0;k<8192;k++)begin
     addr='h6000+k;
     for(int rw=0;rw<2;rw++)begin
      wr=rw;#1;
      if(ok!==(pass!=1))$fatal(1,"RAM permission %h",addr);
      if(pass!=1 && prg!=='h3c0000+k)$fatal(1,"RAM address %h",addr);
     end
    end
    wr=0;addr='h5fff;#1;if(ok)$fatal(1,"below RAM");
   end
   $display("PASS MMC1 8192 WRAM addresses, disable/enable, 4 mirroring modes");
   $display("PASS MMC1""")
        units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(board/'cart_nrom.sv').read_text()+'\n'
        spi.run('registers-'+name,board,'cart1104_tb',units+tb,'',OUT=root)
        print('PASS guards',name,flush=True)


def play(root,key):
    game='dream' if key=='title' else SCENES[key]
    name,crc=GAMES[game]
    small=name=='ser32'
    cfg=f".s1_small(1'b{int(small)}),"
    def adapt(tb):
        tb=change(tb,'nes_probe core(', 'nes_probe core('+cfg)
        return change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
    cap=YOSHI if small else CAP
    frame=int((cap/(key+'.trace')).read_bytes().split(b' ',1)[0])
    buttons=yoshi.pad(game,frame) if small else None
    def scene(k):
        profile={'dream':dream,'tsubasa':world,'yoshi':yoshi}.get(game)
        if not profile:return seed(k,OUT=cap)
        with patch.object(profile,'OUT',cap):return profile.scene(k)
    carts={TREE:CARTS[name]}
    games={key:(TREE,crc)}
    run(key,OUT=root,GAMES=games,CARTS=carts,seed=scene,rom=lambda _:rom(game),
        adapt=adapt,record_trace=True,buttons=buttons,pins_only=key=='title')
    if key!='title':
        spi.checkpoint(OUT=root,CARTS=carts,cart_name=TREE,scene=key)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(key+'-'+f.name))
    world.display(key,OUT=root,GAMES=games,edition=1329)
    if key!='title':
        assert (root/(key+'-gameplay.bin')).read_bytes()==(OLD[key]/(key+'-gameplay.bin')).read_bytes(),key
    print('PASS',key,flush=True)


def control(root,key):
    """Replay a reference discrepancy against the original 128 KiB CHR board."""
    old=root/'control'
    if not (old/'s1rom').exists():shutil.copytree(LARGE,old/'s1rom')
    for p in LARGE.rglob('*'):
        if p.is_file():assert p.read_bytes()==(old/'s1rom'/p.relative_to(LARGE)).read_bytes()
    run(key,OUT=old,GAMES=GAMES,CARTS=CARTS,seed=lambda k:seed(k,OUT=CAP),
        rom=rom,pins_only=True,record_trace=True)
    world.display(key,OUT=old,GAMES=GAMES,edition=1329)
    assert (old/(key+'-pins.txt')).read_bytes()==(root/(key+'-pins.txt')).read_bytes()
    print('PASS control',key,flush=True)


def partial(root):
    """Restore after the fourth write with the inhibit bit still set."""
    board=root/TREE
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().split(' initial begin')[0]
    tb=change(tb,' cart_top dut(',''' bit small_mode,restore;
 bit [25:0] saved;
 cart_top dut(.chr_mask(small_mode ? 20'h07fff : 20'h1ffff),''')
    tb=change(tb,".SaveStateBus_load(1'b0),.SaveStateBus_wren(1'b0)",".SaveStateBus_load(restore),.SaveStateBus_wren(restore)")
    tb=change(tb,".SaveStateBus_Adr(10'd0),.SaveStateBus_Din(64'd0)",".SaveStateBus_Adr(10'd32),.SaveStateBus_Din({38'd0,saved})")
    tb+="""
 initial begin
  for(int m=0;m<2;m++)for(int v=0;v<32;v++)begin
   reset=1;small_mode=m;tick();reset=0;tick();
   shift5('h8000,28);
   for(int i=0;i<3;i++)write_reg('hc000,v>>i & 1);
   addr='hc000;wr=1;data=v>>3 & 1;tick();
   saved=dut.mapper_state;
   if(saved[25]!==1 || saved[20]!==1)$fatal(1,"fourth bit");
   reset=1;tick();reset=0;restore=1;tick();restore=0;
   data=!(v>>4);tick();
   if(dut.mapper_state!==saved)$fatal(1,"consecutive write");
   wr=0;tick();
   data=v>>4;wr=1;preview=1;ppu='h1ffe;#1;
   if(chr!=='h200ffe || hint!==('h200ffe+((v&(m?7:31))<<12)))$fatal(1,"preview");
   tick();wr=0;preview=0;#1;
   if(chr!==hint || dut.mapper_state[14:10]!==v[4:0])$fatal(1,"saved upper bits");
  end
  $display("PASS MMC1 partial restore 64 cases");$finish;
 end
endmodule"""
    units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(board/'cart_nrom.sv').read_text()+'\n'
    spi.run('partial',board,'cart1104_tb',units+tb,'',OUT=root)
    print('PASS partial',flush=True)


def stream(root,game):
    import json
    board=root/TREE
    report=json.loads((OUT/'streams/report.json').read_bytes())[game]
    mask=(1<<CARTS[GAMES[game][0]][2])-1
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().split(' initial begin')[0]
    tb=change(tb,' cart_top dut(',f" cart_top dut(.chr_mask(20'h{mask:x}),")
    tb+="""
 int fd,a,v,b,c,d,n,frames=0,writes=0;
 initial begin
  tick();reset=0;tick();
  fd=$fopen("pins.txt","r");
  if(!fd)$fatal(1,"open");
  while(!$feof(fd))begin
   n=$fscanf(fd,"%d %d %d %d %d",a,v,b,c,d);
   if(n==5)begin
    if(a!=0)begin
     if(b==0)begin wr=0;tick();end
     addr=a;wr=1;data=v;tick();writes++;
    end else begin
     wr=0;
     addr='h8000;#1;
     if(!ok || prg!==(v<<14))$fatal(1,"low PRG frame %d",frames);
     addr='hffff;#1;
     if(!ok || prg!==((b<<14)+16383))$fatal(1,"high PRG frame %d",frames);
     ppu=0;#1;
     if(chr!==('h200000+(c<<12)) || hint!==chr)$fatal(1,"low CHR frame %d",frames);
     ppu='h1fff;#1;
     if(chr!==('h200fff+(d<<12)) || hint!==chr)$fatal(1,"high CHR frame %d",frames);
     frames++;
    end
   end else if(!$feof(fd))$fatal(1,"partial vector");
  end
  $display("PASS MMC1 stream frames=%0d writes=%0d",frames,writes);$finish;
 end
endmodule"""
    units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(board/'cart_nrom.sv').read_text()+'\n'
    log=spi.run('stream-'+game,board,'cart1104_tb',units+tb,'',OUT=root,pins=OUT/'streams'/(game+'.txt'))
    assert f"PASS MMC1 stream frames=7212 writes={report['writes']}" in log
    print('PASS stream',game,flush=True)


def boundary(root):
    """Exercise real BEGIN and STOP across the unrelated memory and NES clocks."""
    board=root/TREE
    live=(board/'nes_live_joint.sv').read_text()
    sync=live[live.index(' wire s1_mem;'):live.index(' nes_probe dut(.*);')]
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
  .s1_small(s1_mem),.load_ready(ready),
  .loaded(loaded),.run_enable(running),.boot_fault(failed),.spi_fault(spi_failed),
  .source_ready204(source),.source_epoch204(epoch),.loaded_bytes(count),
  .rom_request(1'b0),.rom_address(22'b0));
 // Hold the backend idle between the address probes. Sample before the next edge.
 nes_rom_early service(.s1_small(s1_small),.clk(clk),.reset(!source),
  .rom_ready(1'b1),.rom_response(1'b0),.rom_error(1'b0),.rom_request(req),.rom_address(rom_addr),
  .cpu_address_valid(1'b1),.cpumem_read(1'b1),.cpumem_addr(address),.cpu_sample(1'b0),
  .ppu_address_valid(pattern),.ppumem_read(pattern),.ppumem_addr(pattern_addr),
  .ppu_sample(1'b0),.ppu_prefetch_valid(advance),.ppu_prefetch_address(pattern_addr));
 always @(posedge clk) if(source && (!running || !loaded || failed || spi_failed ||
    s1_mem!==s1_small ||
    count!==(s1_small ? 20'h28000 : 20'h40000)))$fatal(1,"unsafe admission");
 int n,id,arg,limit;
 initial begin
  address='h380000;
  for(int phase=0;phase<9;phase++)for(int m=0;m<2;m++)begin
   reset=1;repeat(8)@(negedge clk);#(phase*5+1);reset=0;
   repeat(5)@(negedge mem);
   id=m ? 'hae : 'h94;
   n=m ? 'h28000 : 'h40000;
   limit=m ? 'h208000 : 'h220000;
   arg=67 | (m<<2);
   packet('h60,0,arg);packet('h62,n,0);
   if(source!==0 || running!==0 || loaded!==1 || count!==n)$fatal(1,"before start");
   for(int pass=0;pass<2;pass++)begin
    packet('h63,n,0);packet('h65,0,0);
    if(rx[1]!==id[7:0] || source!==1 || epoch!==1 || s1_small!==m[0])$fatal(1,"profile %d/%d",m,phase);
    @(negedge clk);
    address='h1ffff;#1;if(req!==1 || rom_addr!=='h1ffff)$fatal(1,"PRG");
    address='h20000;#1;if(req!==0)$fatal(1,"PRG overrun");
    address='h380000;#1;if(req!==0)$fatal(1,"RAM");
    for(int k=0;k<2;k++)begin
     pattern=!k;advance=k;
     pattern_addr=limit-1;#1;if(req!==1 || rom_addr!==limit-9)$fatal(1,"CHR plane");
     pattern_addr=limit;#1;if(req!==0)$fatal(1,"CHR overrun");
     pattern_addr='h208000;#1;if(req!==!m)$fatal(1,"CHR bit 15");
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
    root=OUT/sys.argv[1]
    for case in sys.argv[2:] or ['guards','boundary','partial','streams','title',*SCENES,'control-simon']:
        if case=='guards':guards(root)
        elif case=='boundary':boundary(root)
        elif case=='partial':partial(root)
        elif case.startswith('control-'):control(root,case.removeprefix('control-'))
        elif case=='streams':
            for game in GAMES:stream(root,game)
        else:play(root,case)
