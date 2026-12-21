# SPDX-License-Identifier: MIT
"""Replay all MMC3 configurations, including a valid alternate cup frame."""
from unittest.mock import patch
import sys,traceback,shutil
from cross_boards1356 import GAMES,CARTS,SAMPLES,origin,mc,eq
from prepare_boards1356 import OUT,TREE,MODES,E,M
from test_boards1311 import change
import test_boards1347 as prior


def config(tb,name,legacy=False):
    assert not legacy
    _,p,c,vertical=CARTS[name]
    arg=MODES[name]
    cfg=f".wide(1'b{int(p>c)}),.tv_small(1'b{int(bool(arg&4))}),"
    tb=change(tb,'nes_rom_early service(','nes_rom_early service('+cfg)
    return change(tb,'nes_probe core(','nes_probe core('+cfg+f".tv_horizontal(1'b{int(arg==74)}),")


def masks(tb,name):
    _,p,c,vertical=CARTS[name]
    return change(tb,'cart_top dut(',f"cart_top dut(.flags(64'd{4+(vertical<<14)}),.prg_mask(21'h{(1<<p)-1:x}),.chr_mask(20'h{(1<<c)-1:x}),")


def play(root,key):
    mod=origin(key)
    cap=mod.CAP/'extra' if key=='cup' else mod.CAP
    with patch.multiple(prior,config=config,CAP=cap,TREE=TREE,GAMES=GAMES,CARTS=CARTS,rom=mod.rom):
        prior.cold(root,key)
        prior.play(root,key)


def streams(root):
    for key in GAMES:
        mod=origin(key)
        with patch.multiple(prior,add_masks=masks,OUT=mod.OUT,TREE=TREE,GAMES=GAMES,CARTS=CARTS):
            prior.stream(root,key)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    failures=[]
    for kind in sys.argv[2:] or SAMPLES+['streams','guards']:
        try:
            if kind in GAMES:play(root,kind)
            elif kind=='streams':streams(root)
            elif kind=='guards':
                from guards_boards1356 import guards
                guards(root)
            else:raise ValueError(kind)
        except Exception:
            traceback.print_exc()
            failures.append(kind)
    if failures:raise SystemExit(str(failures))
