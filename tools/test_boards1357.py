# SPDX-License-Identifier: MIT
"""Use retained gameplay captures, original cartridge references and the shared Bandai image."""
import sys,traceback
from unittest.mock import patch
from prepare_boards1357 import OUT,TREE,B16,B159,MODES
import play_boards1354 as fc
import play_boards1323 as bd
import test_boards1354 as t16
import test_boards1323 as t159
import diff_boards1354 as diff
from test_boards1311 import change,run,display
import loader_cart1102 as spi

GAMES={**bd.GAMES,**fc.GAMES}
CARTS={**bd.CARTS,**fc.CARTS}
KEYS=['knight','z1','z3','dai','db']


def rom(key):
    return (bd if key in bd.GAMES else fc).rom(key)


def scene(key):
    return key+'16' if key in ('dai','db') else key


def suite(root,key,tests):
    name=GAMES[key][0]
    band=int(key in bd.GAMES)
    cfg=f".band159(1'b{band}),"
    mod=t159 if band else t16
    original=spi.run
    def bind(n,b,top,tb,files,**kw):
        if 'cart_top dut(' in tb:
            flags=f".flags(64'd{159 if band else 16}),"
            if band:flags+=".fcg_eeprom(1'b1),.prg_mask(21'h3ffff),"
            tb=change(tb,'cart_top dut(','cart_top dut('+flags)
        if ' mem(.clk(clk)' in tb:tb=change(tb,' mem(.clk(clk)',' mem('+cfg+'.clk(clk)')
        if 'nes_native_frame201' in tb:tb=change(tb,' dut(', ' dut('+cfg)
        return original(n,b,top,tb,files,**kw)
    def game(*args,adapt,**kwargs):
        def updated(tb):
            tb=adapt(tb).replace('.band_small(','.fcg_small(')
            tb=change(tb,'nes_rom_early service(','nes_rom_early service('+cfg)
            tb=change(tb,'nes_probe core(','nes_probe core('+cfg+(".fcg_eeprom(1'b1)," if band else ''))
            return change(tb,' mem(.clk(clk)',' mem('+cfg+'.clk(clk)')
        return run(*args,adapt=updated,**kwargs)
    if 'diff' in tests:
        diff.compare(root,name,tree=TREE,carts=CARTS,reference_tree=B159 if band else B16)
    with patch.multiple(mod,TREE=TREE,run=game),patch.object(spi,'run',bind):
        mod.suite(root,key,[v for v in tests if v in ('regs','layout','play')])
        if key=='z3' and 'battle' in tests:
            import test_cart1143 as battle
            battle.OUT=fc.CAP/'battle'
            games={'battle':(TREE,GAMES[key][1])}
            def adapt(tb):
                tb=change(tb,'nes_probe core(', "nes_probe core(.fcg_eeprom(1'b1),.fcg_small(1'b0),")
                return change(tb,'nes_rom_early service(', "nes_rom_early service(.fcg_small(1'b0),")
            game('battle',OUT=root,GAMES=games,CARTS={TREE:CARTS[name]},seed=lambda _:battle.scene('z3'),
                 rom=lambda _:rom('z3'),adapt=adapt,pins_only=True,record_trace=True)
            display('battle',OUT=root,GAMES=games,edition=1357)
        if 'display' in tests:display(scene(key),OUT=root,GAMES={scene(key):(TREE,0)},edition=1357)
    print('PASS Bandai',key,tests,flush=True)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    actions=sys.argv[2:]
    failed=[]
    for key in KEYS:
        if ('guards' in actions and len(actions)==1) or (set(actions)&set(KEYS) and key not in actions):continue
        try:
            suite(root,key,actions)
        except Exception:
            traceback.print_exc()
            failed.append(key)
    if 'guards' in actions:
        from guards_boards1357 import check
        check(root)
    if failed:raise SystemExit(str(failed))
