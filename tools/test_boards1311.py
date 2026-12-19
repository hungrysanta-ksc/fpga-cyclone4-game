"""Run via the Starter FLOAT wrapper. Check both profiles on one fitted source tree."""
from pathlib import Path
from unittest.mock import patch
import shutil
import sys

import test_cart1144 as old
from prepare_boards1311 import OUT
from play_cart1144 import CARTS, GAMES, rom
from loader_cart1102 import loader, checkpoint, run as simulate
from test_cart1102 import run
from test_cart1115 import display


def change(tb, src, dst):
    assert src in tb, src
    return tb.replace(src, dst)


def transfers(tb, name):
    small = int(name == 'fcg')
    tb = old.guard(tb, name)
    return geometry_cases(tb,small)


def geometry_cases(tb,small,*,prefix='fcg',family='ba'):
    tb = change(tb, 'wire short_prg;', f'wire short_prg,{prefix}_small;')
    tb = change(tb, '.load_begin(first),', f'.load_begin(first),.{prefix}_small({prefix}_small),')
    tb = change(tb, "packet('h60,0,2", "packet('h60,0,"+str(66+4*small))
    tb = change(tb, "packet('h60,0,3", "packet('h60,0,"+str(67+4*small))
    tb = change(tb, 'bit bad_crc=0;', 'bit bad_crc=0,bad_inverse=0;')
    tb = change(tb, 'b[5]=~arg;', 'b[5]=(~arg)^bad_inverse;')
    tb = change(tb, 'restart();bad_crc=1;', f"""restart();packet('h65,0,0);
   if(rx[1]!==8'h{family} || ready || loaded)$fatal(1,"initial family");
   packet('h60,0,2);
   if(!spi_failed || ready || loaded)$fatal(1,"old BEGIN");
   restart();bad_inverse=1;packet('h60,0,{66+4*small});bad_inverse=0;
   if(!spi_failed || ready || loaded || endpoint.{prefix}_bound)$fatal(1,"bad inverse");
   restart();packet('h60,0,{74+4*small});
   if(!spi_failed || ready || loaded || endpoint.{prefix}_bound)$fatal(1,"unknown mode");
   restart();packet('h60,0,{66+4*small});
   if(!ready || {prefix}_small!==1'b{small})$fatal(1,"bind");
   status(1,0);
   packet('h60,0,{70-4*small});
   if(!spi_failed || loaded || {prefix}_small!==1'b{small})$fatal(1,"rebind");
   restart();bad_crc=1;""")
    return tb


def suite(root, name, tests):
    # The same inputs directory is compiled for both variants, without
    # editing the production source or forcing internal registers.
    small = int(name == 'fcg')
    cfg = f".fcg_small(1'b{small}),"
    chip = {'fcgu': CARTS[name]}
    game = next(k for k, v in GAMES.items() if v[0] == name)
    key = game+'16'
    scenes = {key: ('fcgu', GAMES[game][1])}
    if 'loader' in tests:
        loader('fcgu', OUT=root, CARTS=chip, adapt=lambda tb:transfers(tb,name))
        for f in root.glob('loader-fcgu-*.log'):
            shutil.copyfile(f,root/f.name.replace('fcgu',name))
    if 'regs' in tests:
        def regs(n, b, top, tb, units, **kw):
            m = (1 << CARTS[name][1])-1
            tb = change(tb,'cart_top dut(',f"cart_top dut(.prg_mask(21'd{m}),.chr_mask(20'd{m}),")
            simulate(n,root/'fcgu',top,tb,units,OUT=root)
        with patch.object(old.spi,'run',regs):
            old.registers(name)
    if 'play' in tests:
        def adapt(tb):
            tb = change(tb,'nes_probe core(', 'nes_probe core('+cfg)
            return change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
        old.OUT = OUT/'captures'
        trace = (old.OUT/(key+'.trace')).read_bytes()
        frame = int(trace.split(b' ',1)[0])
        run(key, OUT=root, GAMES=scenes, CARTS=chip, seed=old.scene, buttons=old.pad(frame),
            rom=lambda _:rom(game), adapt=adapt, record_trace=True)
        checkpoint(OUT=root, CARTS=chip, cart_name='fcgu', scene=key)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(name+'-'+f.name))
        display(key, OUT=root, GAMES=scenes, edition=1311)
    print('PASS', name, tests, flush=True)


if __name__ == '__main__':
    for n in CARTS:
        suite(OUT/sys.argv[1], n, sys.argv[2:] or ['loader','regs','play'])
