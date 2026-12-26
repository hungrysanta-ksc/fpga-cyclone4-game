# SPDX-License-Identifier: MIT
"""Drive linked firmware transactions into production SPI endpoint + ROM boot."""
import sys
import traceback
from board_fps1409 import OUT,BASE,TREES
from check_fps1408 import GAMES,rom
from loader_cart1102 import run,TESTS

def frames(k,mode):
    raw=(OUT/'arm01'/f'{k}-{mode}.spi').read_bytes()
    assert len(raw)%8==0
    return [raw[i:i+8] for i in range(0,len(raw),8)]

def test(k,prior=False):
    chip,name,_=GAMES[k]
    from images_fps1409 import trial
    b=BASE/TREES[name]/name if prior else trial(name)/name
    total=len(rom(k).read_bytes())-16
    prg=0x100000 if name in ('m5a','m5j') else 0x80000
    w=total.bit_length() if name!='m5a' else 22
    dbg,rel=frames(k,'debug'),frames(k,'release')
    assert [d[0] for d in dbg]==[0x65,0x60,0x65,0x61]
    assert [d[0] for d in rel]==[0x65,0x65,0x60,0x65,0x62,0x65,0x65,0x63,0x65,0x64,0x65]
    assert rel[2][4]==(dbg[1][4]|1)
    tb=(TESTS/'namco1099_loader.sv').read_text().split(" initial begin")[0]
    tb=tb.replace("8'h92",f"8'h{chip:02x}").replace('[20:0]',f'[{w-1}:0]').replace('.short_prg(short_prg),','')
    if name=='m5a':
        tb=tb.replace('wire short_prg;', 'wire short_prg,mz_ext;')
        tb=tb.replace('endpoint(.mem_clk','endpoint(.mz_ext(mz_ext),.mz_small(short_prg),.mem_clk')
        tb=tb.replace('boot(.clk','boot(.mz_ext(mz_ext),.short_prg(short_prg),.clk')
        tb=tb.replace('boot.loader.loaded_bytes=addr;', 'boot.loader.loaded_bytes=addr;boot.loader.page_full=(&addr[15:0]);')
    tb+=r"""
 task automatic arm(input logic [63:0] data);
  ss=0;#120;
  for(int j=0;j<8;j++)for(int i=7;i>=0;i--)begin
   mosi=data[56-j*8+i];#60;sck=1;#60;rx[j][i]=miso;sck=0;
  end
  #120;ss=1;#2500;
 endtask
 task automatic check_status(input byte flags,input int length);
  if(rx[1]!==PROFILE || rx[2]!==flags || {rx[4],rx[5],rx[6]}!==24'(length) ||
     count!==length || spi_failed || failed)$fatal(1,"response %h/%h flags=%h actual=%h need=%h",rx[1],rx[2],flags,count,length);
 endtask
 initial begin
 """
    tb+=f"prg={prg};n={total};restart();\n"
    for i,p in enumerate(rel):
        tb+=f"arm(64'h{p.hex()});\n"
        if i==3 and prior:
            tb+="""
  if(!spi_failed || endpoint.error_code!==3 || running)$fatal(1,"old board did not reject release");
  $display("PASS reproduced release BEGIN fault %h error=3",PROFILE);$finish;
 """
            break
        if i in (0,1,3,5,6,8,10):
            flags={0:0,1:0,3:0,5:130,6:130,8:134,10:2}[i]
            tb+=f'check_status({flags},{total if i>=3 else 0});\n'
    if not prior:
        tb+=r"""
   packet('h63,n,0);
   if(!spi_failed || running)$fatal(1,"unauthorized restart after STOP");
   restart();
 """
        for i,p in enumerate(dbg):
            tb+=f"arm(64'h{p.hex()});\n"
            if i==2:tb+='check_status(1,0);\n'
        tb+=r"""
   status(1,1);
   // Advance the byte counter for long images, exercising both sides of each boundary.
   edge_write(prg-1);
   if(n>prg)begin edge_write(prg);edge_write(prg+8);edge_write(n-1);end
   if(ready || !boot.loader.count_complete)$fatal(1,"debug length");
   packet('h62,n,0);status(2,n);
   packet('h63,n,0);if(!spi_failed || running)$fatal(1,"unverified debug start");
   restart();packet('h60,0,DBG);packet('h62,0,0);
   if(!(spi_failed || failed)||loaded)$fatal(1,"short data");
   restart();packet('h60,0,REL ^ 8'h20);
   if(!spi_failed || running)$fatal(1,"wrong size");
   restart();arm(64'hBAD);
   if(!spi_failed || loaded || running)$fatal(1,"bad crc");
   restart();packet('h60,0,REL);packet('h62,n,0);status('h82,n);
   repeat(2)begin
     packet('h63,n,0);status('h86,n);
     packet('h64,n,1);status('h82,n);
   end
   packet('h66,0,0);readback(0);
   @(negedge clk);endpoint.check_next=prg-1;
   readback(prg-1);
   if(n>prg)begin
     readback(prg);
     @(negedge clk);endpoint.check_next=n-1;
     readback(n-1);
   end
   packet('h69,n,0);status('h82,n);
   packet('h63,n,0);status('h86,n);
   packet('h64,n,0);status(2,n);
   $display("PASS %h ARM release and debug prefix, length, faults, readback, restart and STOP",PROFILE);
   $finish;
 """.replace('DBG',str(dbg[1][4])).replace('REL',str(rel[2][4])).replace('BAD',f'{int.from_bytes(rel[2],"big")^256:016x}')
    tb+='\nend\nendmodule\n'
    return run('spi-'+name+('-old' if prior else ''),b,'namco1099_loader',tb,'nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi',OUT=OUT)

if __name__=='__main__':
    bad=[]
    for k in sys.argv[1:]:
        try:
            if k=='delay':
                from late_fps1409 import test_delay
                test_delay()
            elif k.startswith('scene-'):
                from scene_fps1409 import replay
                replay(k[6:])
            else:test(k.split('-')[0],k.endswith('-old'))
            print('PASS',k,flush=True)
        except Exception:
            traceback.print_exc()
            bad.append(k)
    if bad:raise SystemExit(str(bad))
