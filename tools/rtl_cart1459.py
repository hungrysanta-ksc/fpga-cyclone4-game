# SPDX-License-Identifier: MIT
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copyfile
from prepare_cart1459 import OUT,ARM
from loader_cart1102 import run,loader
from unittest.mock import patch
import loader_cart1102 as runner

mother=OUT/'191/fit6/inputs'
goemon=OUT/'v4c/fit4/inputs'

def gates():
    rtl=(mother/'rtl/nes.v').read_text()
    gate=rtl[rtl.index('wire sprite_wait;'):rtl.index('assign refresh    = corepause_active')]
    sv=Path(__file__).with_name('test_cart1459.sv').read_text().replace('@GATE@',gate)
    sv+='\n'+rtl[rtl.index('module nes_sprite_wait1069'):]
    sv+='\n'+(goemon/'cart_nrom.sv').read_text()
    run('guard',mother,'test1459',sv,'nes_rom_service',OUT=OUT,pins=OUT/'goemon.pins')

def spi(game):
    wide=game=='goemon'
    board=goemon if wide else mother
    cart=(0xb7,19,19,None) if wide else (0x87,19,17,None)
    def adapt(tb):
        for profile,flag in [('debug',0x42 if wide else 2),('release',0x43 if wide else 3)]:
            spi=(ARM/f'{game}-{profile}.spi').read_bytes()
            assert [spi[k+4] for k in range(0,len(spi),8) if spi[k]==0x60]==[flag]
        if wide:
            tb=tb.replace('boot.loader.loaded_bytes=addr;','boot.loader.loaded_bytes=addr;boot.loader.page_full=(&addr[15:0]);')
            tb=tb.replace("8'hb7","8'hc9").replace("wire short_prg;","wire short_prg,mz_ext;")
            tb=tb.replace("endpoint(.mem_clk","endpoint(.mz_ext(mz_ext),.mem_clk")
            tb=tb.replace(".short_prg(short_prg),",".mz_small(short_prg),",1)
            tb=tb.replace("boot(.clk","boot(.mz_ext(mz_ext),.clk")
            tb=tb.replace("packet('h60,0,2","packet('h60,0,66").replace("packet('h60,0,3","packet('h60,0,67")
            tb=tb.replace("   edge_write(0);",'''   if(mz_ext || short_prg)$fatal(1,"geometry");
   edge_write(0);''')
            tb=tb.replace("   prg=524288;",'''   restart();packet('h65,0,0);
   if(rx[1]!==8'hec)$fatal(1,"unbound id");
   restart();packet('h60,0,2);if(!spi_failed)$fatal(1,"wrong profile");
   prg=524288;''')
        else:
            tb=tb.replace('boot.loader.loaded_bytes=addr;', 'boot.loader.loaded_bytes=addr;boot.loader.low_full=(&addr[7:0]);')
            tb=tb.replace("20'h00008","20'h80000")
        return tb
    def invoke(n,unused,top,sv,files,**kw):
        if wide:
            return run(n,board,top,sv,files,**kw)
        # Quartus accepts the forward reference to shift. Questa requires
        # the declaration before the first always block. No logic edits.
        with TemporaryDirectory() as temp:
            target=Path(temp)
            for stem in files.split():
                copyfile(board/(stem+'.sv'),target/(stem+'.sv'))
            p=target/'nes_rom_spi.sv'
            s=p.read_text()
            decl=' reg [7:0] shift,command,arg,crc; reg inverse_ok,crc_ok,tail_ok;'
            assert s.count(decl)==1
            p.write_text(s.replace(decl,'').replace(' reg arg_write,reply_prefix;',decl+'\n reg arg_write,reply_prefix;'))
            return run(n,target,top,sv,files,**kw)
    with patch.object(runner,'run',invoke):
        loader(game,OUT=OUT,CARTS={game:cart},adapt=adapt)

if __name__=='__main__':
    gates()
    spi('mother')
    spi('goemon')
