# SPDX-License-Identifier: MIT
"""Extend the original MMC3 tests to cover the sixth BEGIN geometry."""
from play_boards1361 import OUT,MODES,TREE,CARTS,STANDARD
from test_boards1356 import prior,change,masks
from unittest.mock import patch
import guards_boards1356 as old
import loader_cart1102 as spi

def guards(root,kind):
    assert kind=='guards'
    simulate=spi.run
    def inject(n,b,t,tb,*args,**kw):
        if n=='addresses':
            tb=change(tb,'bit wide,small_rom;', 'bit wide,small_rom,h;')
            tb=change(tb,'dut(.wide(wide)','dut(.tv_horizontal(h),.wide(wide)')
            tb=change(tb,'bits<=19','bits<=20')
            tb=change(tb,'small_rom=!bits[0];','h=bits==20; small_rom=!h && !bits[0];')
            tb=change(tb,'p=1<<bits;','p=1<<(h?18:bits);')
            tb=change(tb,'p>>wide','p>>(wide && !h)')
        elif n=='boundary':
            tb=change(tb,'m<5','m<6')
            tb=change(tb,"   endcase","    5: begin id='h99;prg='h40000;limit='h240000;arg=91;end\n   endcase")
            tb=change(tb,'service(.wide(wide)','service(.tv_horizontal(tv_horizontal),.wide(wide)')
            tb=tb.replace('45 ','54 ')
        elif n.startswith('writes-'):
            name=n[7:]
            tb=change(tb,f".wide(1'b{int(CARTS[name][1]>CARTS[name][2])}),",f".wide(1'b{(MODES[name]>>4)&1}),.tv_horizontal(1'b{(MODES[name]>>3)&1}),")
        elif n.startswith('boot-'):
            tb=change(tb,"8'hda","8'hdd")
        return simulate(n,b,t,tb,*args,**kw)
    with patch.multiple(old,TREE=TREE,MODES=MODES,CARTS=CARTS),patch.object(spi,'run',inject),patch.multiple(prior,add_masks=masks,TREE=TREE,GAMES=STANDARD,CARTS=CARTS):
        for name in ['hkrom',*old_modes()]:
            if name!='hkrom':prior.registers(root,name,horizontal=not CARTS[name][3])
            old.loader(root,name)
            old.write_edges(root,name)
            print('PASS registers/boot',name,flush=True)
        old.addresses(root)
        old.boundary(root)

def old_modes():
    return [n for n in MODES if n!='hkrom']
