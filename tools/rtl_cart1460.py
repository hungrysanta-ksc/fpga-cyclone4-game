# SPDX-License-Identifier: MIT
from pathlib import Path
from prepare_cart1460 import OUT,ARM
from loader_cart1102 import run,loader
from unittest.mock import patch
import loader_cart1102 as runner

board=OUT/'signoff/inputs'
cases={'gun':(17,17,0x9c,0x4e),'castle':(18,17,0x9c,0x46),
       'dbz':(19,19,0xb7,0x42),'dan':(19,20,0x90,6),'gundam':(20,20,0x90,2)}

def spi(game):
    p,c,chip,flag=cases[game]
    def adapt(tb):
        for i,profile in enumerate(('debug','release')):
            spi=(ARM/f'{game}-{profile}.spi').read_bytes()
            assert [spi[k+4] for k in range(0,len(spi),8) if spi[k]==0x60]==[flag+i]
        tb=tb.replace('boot.loader.loaded_bytes=addr;','boot.loader.loaded_bytes=addr;boot.loader.page_full=(&addr[15:0]);')
        tb=tb.replace("8'hb7",f"8'h{chip:02x}").replace("wire short_prg;","wire short_prg,mz_ext,elrom;")
        tb=tb.replace("endpoint(.mem_clk","endpoint(.mz_ext(mz_ext),.elrom(elrom),.mem_clk")
        tb=tb.replace(".short_prg(short_prg),",".mz_small(short_prg),",1)
        tb=tb.replace("boot(.clk","boot(.mz_ext(mz_ext),.elrom(elrom),.clk")
        tb=tb.replace("packet('h60,0,2",f"packet('h60,0,{flag}").replace("packet('h60,0,3",f"packet('h60,0,{flag+1}")
        tb=tb.replace("   edge_write(0);",f"""   if({{mz_ext,short_prg,elrom}}!==3'd{(4 if flag<64 else 0)+((flag>>1)&2)+((flag>>3)&1)})$fatal(1,"geometry");
   edge_write(0);""")
        tb=tb.replace(f"   prg={1<<p};",f"""   restart();packet('h65,0,0);
   if(rx[1]!==8'hdc)$fatal(1,"unbound id");
   restart();packet('h60,0,74);if(!spi_failed)$fatal(1,"wrong profile");
   prg={1<<p};""")
        # Flip the physical PRG/CHR selector. A20 is unused in the
        # extended geometries so toggling it cannot model a bank swap.
        tb=tb.replace(' initial begin\n  for(int half',""" always @(negedge clk)if(boot.loader.active_reset && boot.check_loaded)
   $fatal(1,"checker active during reset");
 initial begin
  for(int half""")
        return tb.replace("force boot.check_pins=22'h100000","force boot.check_pins=22'h200000")
    def invoke(n,unused,top,sv,files,**kw):
        return run(n,board,top,sv,files,**kw)
    with patch.object(runner,'run',invoke):
        loader(game,OUT=OUT,CARTS={game:(0xb7,p,c,None)},adapt=adapt)

def replay():
    masks=[l for l in (board/'nes_probe.sv').read_text().splitlines() if l.startswith(('.prg_mask(','.chr_mask('))]
    assert len(masks)==2
    sv=Path(__file__).with_name('test_cart1460.sv').read_text(encoding='utf-8-sig').replace('@MASKS@','\n'.join(masks))
    run('gun',board,'gun1460',sv,'cart_nrom nes_exrom_voyage1073',OUT=OUT,pins=OUT/'gun.pins')

if __name__=='__main__':
    replay()
    for game in cases:spi(game)
