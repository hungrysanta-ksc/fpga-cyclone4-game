# SPDX-License-Identifier: MIT
"""Test the real JBK SRAM owner transfer, collector and existing display lease."""
from pathlib import Path
from board_cart1454 import OUT,BASE
from loader_cart1102 import run
from guard_cart1452 import loader,spi


def guards():
    root=OUT/'jbr/share'
    src=Path(__file__).with_name('jbk1454.sv').read_text()
    files='nes_checkpoint_memory nes_chr_snapshot nes_capture_lease201'
    before=src[:src.index('   blocked=1;tick();if(!ok || permitted)')] + '''
   blocked=1;tick();if(ok || permitted)$fatal;
   get(displayed,8'h3a);blocked=0;tick();finish();
   if(!ok)$fatal;
   $display("PASS 1452 cannot share until retire");
   $finish;
 end
endmodule
'''
    before=before.replace('.release_capture(clear),.display_owned(display),.display_gen(displayed),',
                          ".retire(retire && permitted),.start_gen(gen+16'd1),.retire_gen(done),")
    for name,board,test in [('prior',BASE,before),('share',root/'jbk',src)]:
        result=run(name,board,'jbk1454',test,files,OUT=root)
        print(next(s for s in result.splitlines() if '# PASS ' in s),flush=True)
    loader(root)
    spi(root.name,family='jbk',base=root.parent)


if __name__=='__main__':guards()
