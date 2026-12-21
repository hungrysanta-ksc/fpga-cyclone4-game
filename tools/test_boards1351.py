# SPDX-License-Identifier: MIT
"""Exercise the bound MMC5 mode with the original 1160 trace and slot oracles."""
import sys
from prepare_boards1351 import OUT,TREE,PROBES
import test_cart1160 as unit
from play_cart1160 import RAM,rom
from scene_cart1160 import scene,adapt
from test_cart1102 import run


def test(root,tag,mode):
    small="1'b"+str(int(tag=='gaiden'))
    if mode in ('walker1160','map1160','shadow1160'):
        unit.run(tag,mode,root=root,tree=TREE,small=small)
    elif mode=='bounds':
        from loader_cart1102 import run as sim
        from replay_cart1088 import TESTS
        base=(TESTS/'ff3_spi_tb.sv').read_text()
        tb=base[:base.index(' wire link_sleep')].replace('[12:0] bat_addr','[13:0] bat_addr')
        tb+=" wire bus_reply=miso;\n nes_checkpoint_spi dut(.mw_small("+small+"),.*);\n"
        tb+=base[base.index(' integer saves='):base.index(' initial if(LINK)')]
        tb+="""localparam int N=@BAT@, WORDS=33505+N/8;
 initial begin
   #100;reset=0;paused=1;drained=1;
   packet(1,0,0);
   packet(8,N-1,8'had);
   if(writes!=1 || bat_addr!==N-1 || bat_data!==8'had)$fatal(1,"last SRAM");
   packet(8,N,0); packet(8,65535,0);packet(8,0,0,13,1);
   if(writes!=1)$fatal(1,"SRAM overrun or bad CRC");
   packet(3,0,0);
   issue(0,WORDS-1,64'h12345678);
   packet(5,WORDS-1,64'h12345678);
   if(acks!=1 || dut.fault)$fatal(1,"last word");
   issue(0,WORDS,1);
   packet(5,WORDS,1);
   if(acks!=1 || !dut.fault)$fatal(1,"slot overrun");
   $display("PASS SRAM %0d slot %0d boundaries and CRC",N,WORDS);$finish;
 end
endmodule
""".replace('@BAT@',str(RAM[tag]))
        sim(tag+'-bounds',root/TREE,'ff3_spi_tb',tb,'nes_checkpoint_spi',OUT=root)
    elif mode=='play':
        key=tag+'30'
        def patch(tb):
            tb=adapt(tb,tag)
            assert tb.count('nes_probe core(')==1
            return tb.replace('nes_probe core(','nes_probe core(.mw_small('+small+'),')
        run(key,OUT=root,CARTS={TREE:(185 if tag=='z2' else 184,20,18,1)},GAMES={key:(TREE,0)},
            rom=lambda _:rom(tag),seed=lambda _:scene(tag,key),buttons=0,adapt=patch)
        for suffix in ('-gameplay.bin','-pins.txt'):
            assert (root/(key+suffix)).read_bytes()==(PROBES/'nes-cart1160'/(key+suffix)).read_bytes(),suffix
    elif mode=='boot':
        from test_cart1153 import boot
        def patch(tb):
            return tb.replace("restart();packet('h60,0,2+fast);","""restart();packet('h65,0,0);
   if(rx[1]!==8'hd7 || spi_failed)$fatal(1,"initial profile");
   packet('h60,0,@ARG@+fast);
   if(top.mw_small!==@SMALL@)$fatal(1,"bound profile");""".replace('@ARG@','70' if tag=='gaiden' else '66').replace('@SMALL@',small)).replace(
                '  if(OLD)$display',"""  packet('h60,0,PROFILE==8'hb8 ? 66 : 70);
  if(!spi_failed || top.mw_small!==@SMALL@)$fatal(1,"illegal rebind");
  restart();packet('h60,0,2);
  if(!spi_failed || top.control.mw_bound)$fatal(1,"untyped BEGIN");
  if(OLD)$display""".replace('@SMALL@',small))
        boot(root=root,name=TREE,profile=185 if tag=='z2' else 184,size=1048576,adapt_boot=patch)
        (root/'boot-m5w-vsim.log').replace(root/f'boot-{tag}-vsim.log')
    else:
        raise ValueError(mode)


if __name__=='__main__':
    for mode in sys.argv[2:]:
        for tag in RAM:
            test(OUT/sys.argv[1],tag,mode)
            print('PASS',tag,mode,flush=True)
