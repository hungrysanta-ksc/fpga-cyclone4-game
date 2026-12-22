# SPDX-License-Identifier: MIT
"""Use one fitted design for all three legacy Bandai 16 profiles."""
import shutil
import sys
from unittest.mock import patch
from prepare_boards1354 import OUT,TREE
from play_boards1354 import CAP,CARTS,GAMES,rom
from test_boards1311 import geometry_cases,change,run,display
import test_cart1142 as ee
import test_cart1144 as fcg
import loader_cart1102 as spi


def suite(root,game,tests):
    name,crc=GAMES[game]
    small=int(name=='fcg')
    serial=int(name=='b16e')
    chip={TREE:CARTS[name]}
    key=game if serial else game+'16'
    games={key:(TREE,crc)}
    cfg=f".fcg_small(1'b{small}),"
    ee.OUT=fcg.OUT=CAP
    if 'regs' in tests:
        simulate=spi.run
        def regs(n,b,top,tb,units,**kw):
            mask=(1<<CARTS[name][1])-1
            tb=change(tb,'cart_top dut(',f"cart_top dut(.fcg_eeprom(1'b{serial}),.prg_mask(21'd{mask}),.chr_mask(20'd{mask}),")
            if not serial:
                tb=change(tb,'snapshot();paused=1;',"""snapshot();
  if(saved[1]!=={40'd0,2'd3,4'd15,2'b01,16'd1})$fatal(1,"FCG packed word");
  wordaddr=34;for(int k=0;k<8;k++)begin lane=k;#1;if(result!==0)$fatal(1,"EEPROM alias");end
  paused=1;""")
            simulate(n,root/TREE,top,tb,units,OUT=root,pins=kw.get('pins'))
        with patch.object(spi,'run',regs):
            if serial:ee.test256()
            else:fcg.registers(name)
    if 'loader' in tests:
        def transfer(tb):
            base=ee.reset_guard(tb) if serial else fcg.guard(tb,name)
            tb=geometry_cases(base,small,family='d8')
            if not small:
                tb=change(tb,"packet('h60,0,74)","packet('h60,0,78)")
            if serial:
                tb=change(tb,"packet('h60,0,66","packet('h60,0,74")
                tb=change(tb,"packet('h60,0,67","packet('h60,0,75")
            return change(tb,"if(!ready || fcg_small",f"if(!ready || endpoint.fcg_eeprom!==1'b{serial} || fcg_small")
        spi.loader(TREE,OUT=root,CARTS=chip,adapt=transfer)
        for f in root.glob('loader-'+TREE+'-*.log'):
            shutil.copyfile(f,root/f.name.replace(TREE,name))
    if 'play' in tests:
        def adapt(tb):
            tb=change(tb,'nes_probe core(',f"nes_probe core(.fcg_eeprom(1'b{serial}),"+cfg)
            return change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
        frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
        run(key,OUT=root,GAMES=games,CARTS=chip,seed=ee.scene if serial else fcg.scene,
            rom=lambda _:rom(game),adapt=adapt,record_trace=True,buttons=None if serial else fcg.pad(frame))
        spi.checkpoint(OUT=root,CARTS=chip,cart_name=TREE,scene=key)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(key+'-'+f.name))
    if 'display' in tests:
        display(key,OUT=root,GAMES=games,edition=1354)
    print('PASS',key,tests,flush=True)


if __name__=='__main__':
    for k in GAMES:
        if not set(sys.argv[2:]).intersection(GAMES) or k in sys.argv[2:]:
            suite(OUT/sys.argv[1],k,sys.argv[2:] or ['regs','loader','play','display'])
