# SPDX-License-Identifier: MIT
"""All three latch profiles on the same tree. Run with the Starter FLOAT wrapper."""
from unittest.mock import patch
import sys
import shutil
import test_cart1147 as ax
import test_cart1145 as ux
import test_cart1129 as legacy
from test_cart1102 import run,seed
from test_boards1311 import change,geometry_cases
from prepare_boards1328 import OUT,TREE
from play_boards1328 import CAP,CARTS,GAMES,SCENES,OLD,rom,direct
import loader_cart1102 as spi


def guards(root):
    for name,cart in CARTS.items():
        is_ax=int(name=='ax256')
        wide=int(name=='ux512')
        profile=ax if is_ax else ux
        simulate=spi.run
        def registers(n,b,top,body,units,**kw):
            body=change(body,'cart_top dut(',f"cart_top dut(.prg_mask(21'h{(1<<cart[1])-1:x}),")
            if not is_ax:
                # Sweep upper bits as well as the physical latch bits.
                body=change(body,"16'h8002","16'hc002")
                if wide:
                    body=change(body,'mask=(2 << (m>>2))-1;', 'mask=31;')
                    body=change(body,'15:j','31:j')
                    body=change(body,'15-i','31-i')
                body=change(body,'for(int i=0;i<16;i++)begin','for(int i=0;i<256;i++)begin')
                body=change(body,'for(int j=0;j<16;j++)begin','for(int j=0;j<256;j++)begin')
                body=change(body,"'hf0+i","i")
                body=change(body,"'hf0+j","j")
                body=change(body,'for(int j=0;j<16384;j++)begin',
                            f'if(i>={32 if wide else 16})continue;\n    for(int j=0;j<16384;j++)begin')
            return simulate(n,b,top,body,units,**kw)
        with patch.object(profile,'OUT',root),patch.object(profile,'CARTS',{TREE:cart}),patch.object(spi,'run',registers):
            profile.registers(TREE)
            for f in root.glob('registers-'+TREE+'-*.log'):
                shutil.copyfile(f,root/f.name.replace(TREE,name))
        def transfer(tb):
            tb=profile.guard(tb,name)
            tb=change(tb,'wire direct;', 'wire direct; wire short_prg;')
            tb=geometry_cases(tb,is_ax,prefix='ax',family='c4')
            # Size and mapper are mutually exclusive. Direct/AND remains independent.
            tb=change(tb,f"packet('h60,0,{74+4*is_ax});","packet('h60,0,86);")
            if wide:
                for old in (66,67):
                    tb=change(tb,f"packet('h60,0,{old}",f"packet('h60,0,{old+16}")
            tb=change(tb,'wire direct;', 'wire direct,wide_prg;')
            tb=change(tb,'.ax_small(ax_small),','.wide_prg(wide_prg),.ax_small(ax_small),')
            tb=change(tb,'.read_reset(!running),.load_begin(first),.wide_prg(wide_prg),.ax_small(ax_small),',
                      '.read_reset(!running),.load_begin(first),.wide_prg(wide_prg),')
            tb=change(tb,"if(!ready || ax_small",f"if(!ready || wide_prg!==1'b{wide} || ax_small")
            tb=change(tb,'if(direct!==half[0])',f"if(wide_prg!==1'b{wide} || direct!==half[0])")
            return tb
        spi.loader(TREE,OUT=root,CARTS={TREE:cart},adapt=transfer)
        for f in root.glob('loader-'+TREE+'-*.log'):
            shutil.copyfile(f,root/f.name.replace(TREE,name))
        print('PASS guards',name,flush=True)


def play(root,key):
    game=SCENES[key]
    name,crc=GAMES[game]
    chip={TREE:CARTS[name]}
    profile=ax if game=='rash' else ux if game in ('hera','dq2') else legacy
    frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
    buttons=None if profile is legacy else profile.pad(game,frame)
    def adapt(tb):
        cfg=f".wide_prg(1'b{int(name=='ux512')}),"
        tb=change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
        return change(tb,'nes_probe core(',f"nes_probe core({cfg}.ax_small(1'b{int(name=='ax256')}),.ux_direct(1'b{direct(game)}),")
    with patch.object(profile,'OUT',CAP):
        run(key,OUT=root,GAMES={key:(TREE,crc)},CARTS=chip,seed=profile.scene,rom=lambda _:rom(game),
            adapt=adapt,record_trace=True,buttons=buttons)
    spi.checkpoint(OUT=root,CARTS=chip,cart_name=TREE,scene=key)
    for f in root.glob('checkpoint-*.log'):
        shutil.copyfile(f,root/(key+'-'+f.name))
    data=(root/(key+'-gameplay.bin')).read_bytes()
    assert data==(OLD[key]/(key+'-gameplay.bin')).read_bytes()
    assert seed(key,OUT=CAP/'following')[784:8976]==data[784:8976]
    with patch.object(ax,'OUT',root):
        ax.display(key,False,root/TREE)
    for f in root.glob('replay-1147-'+key+'-*.log'):
        shutil.copyfile(f,root/f.name.replace('1147','1328'))
    print('PASS',key,flush=True)


def stream(root,game):
    import json
    board=root/TREE
    report=json.loads((OUT/'streams/report.json').read_bytes())[game]
    axrom=game=='rash'
    flags=(0x8007 if axrom else 0xc002) | (direct(game)<<17)
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().split(' initial begin')[0]
    bus=next(l for l in (board/'rtl/nes.v').read_text().splitlines() if l.startswith('assign prg_din ='))
    tb=change(tb,'.prg_din(data)','.prg_din(prg_din)')
    tb=change(tb,' cart_top dut(',f"""
 wire prg_conflict,prg_conflict_d0;
 wire [7:0] dbus=data;
 wire [7:0] prg_din;
 bit [7:0] cpumem_din;
 {bus}
 cart_top dut(.prg_mask(21'h{(1<<CARTS[GAMES[game][0]][1])-1:x}),.flags(64'd{flags}),.prg_conflict(prg_conflict),.prg_conflict_d0(prg_conflict_d0),""")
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
    log=spi.run('stream-'+game,board,'cart1104_tb',units+tb,'',OUT=root,pins=OUT/'streams'/(game+'.txt'))
    assert f"PASS latch stream frames=7212 writes={report['writes']}" in log
    print('PASS stream',game,flush=True)


def boundary(root):
    """Exercise real BEGIN and STOP across the unrelated memory and NES clocks."""
    board=root/TREE
    live=(board/'nes_live_joint.sv').read_text()
    sync=live[live.index(' wire ux_direct_raw;'):live.index(' nes_probe dut(.*);')]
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
  .ux_direct(ux_direct_raw),.wide_prg(wide_mem),.ax_small(ax_mem),.load_ready(ready),
  .loaded(loaded),.run_enable(running),.boot_fault(failed),.spi_fault(spi_failed),
  .source_ready204(source),.source_epoch204(epoch),.loaded_bytes(count),
  .rom_request(1'b0),.rom_address(22'b0));
 // Hold the backend idle between the address probes. Sample before the next edge.
 nes_rom_early service(.wide_prg(wide_prg),.clk(clk),.reset(!source),
  .rom_ready(1'b1),.rom_response(1'b0),.rom_error(1'b0),.rom_request(req),.rom_address(rom_addr),
  .cpu_address_valid(1'b1),.cpumem_read(1'b1),.cpumem_addr(address),.cpu_sample(1'b0),
  .ppu_address_valid(1'b0),.ppumem_read(1'b0),.ppu_sample(1'b0),.ppu_prefetch_valid(1'b0));
 always @(posedge clk) if(source && (!running || !loaded || failed || spi_failed ||
    wide_mem!==wide_prg || ax_mem!==ax_small || ux_direct_raw!==ux_direct ||
    count!==(wide_prg ? 20'h80000 : 20'h40000)))$fatal(1,"unsafe admission");
 int n,id,arg;
 initial begin
  address='h380000;
  for(int phase=0;phase<9;phase++)for(int m=0;m<3;m++)begin
   reset=1;repeat(8)@(negedge clk);#(phase*5+1);reset=0;
   repeat(5)@(negedge mem);
   id=(m==0)?'had:(m==1)?'hb0:'h9d;
   n=(m==0)?'h80000:'h40000;
   arg=67 | ((m==0)?16:(m==1)?4:0) | ((phase&1)<<3);
   packet('h60,0,arg);packet('h62,n,0);
   if(source!==0 || running!==0 || loaded!==1 || count!==n)$fatal(1,"before start");
   for(int pass=0;pass<2;pass++)begin
    packet('h63,n,0);packet('h65,0,0);
    if(rx[1]!==id[7:0] || source!==1 || epoch!==1 || wide_prg!==(m==0) ||
       ax_small!==(m==1) || ux_direct!==phase[0])$fatal(1,"profile %d/%d",m,phase);
    @(negedge clk);
    address=n-1;#1;if(req!==1 || rom_addr!==n-1)$fatal(1,"last byte");
    address=n;#1;if(req!==0)$fatal(1,"overrun");
    address='h40000;#1;if(req!==(m==0))$fatal(1,"bank 16");
    address='h380000;#1;if(req!==0)$fatal(1,"RAM");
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
    for key in sys.argv[2:] or ['guards',*SCENES]:
        if key=='guards':guards(root)
        elif key=='boundary':boundary(root)
        elif key=='streams':
            for game in GAMES:stream(root,game)
        else:play(root,key)
