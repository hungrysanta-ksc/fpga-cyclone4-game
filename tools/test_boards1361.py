# SPDX-License-Identifier: MIT
from play_boards1361 import *
from unittest.mock import patch
from test_boards1356 import prior,masks,change,origin,SAMPLES
from test_cart1102 import seed,run
import test_cart1107 as hk
import loader_cart1102 as spi
import traceback

def config(tb,name,legacy=False):
    assert not legacy
    m=MODES[name]
    cfg=f".wide(1'b{int(bool(m&16))}),.tv_small(1'b{int(bool(m&4))}),.tv_horizontal(1'b{int(bool(m&8))}),"
    tb=change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
    return change(tb,'nes_probe core(','nes_probe core('+cfg)

def registers(root):
    real=spi.run
    def inject(n,b,t,sv,*args,**kw):
        sv=change(sv,"cart_top dut(","cart_top dut(.flags(64'd2097156),.prg_mask(21'h3ffff),.chr_mask(20'h3ffff),")
        return real(n,b,t,sv,*args,**kw)
    with patch.object(spi,'run',inject),patch.object(hk,'OUT',root):
        # The original test locates its mapper under the retired board name.
        board=root/'hkrom'
        if not board.exists():
            (board/'rtl').mkdir(parents=True)
            for path in ('rtl/regs_savestates.sv','cart_nrom.sv'):
                shutil.copyfile(root/TREE/path,board/path)
        assert (board/'cart_nrom.sv').read_bytes()==(root/TREE/'cart_nrom.sv').read_bytes()
        hk.registers(OUT=root)

def star(root,key):
    def scene(_):
        d=seed('star',OUT=OUT/key)
        d[20]&=~8
        return d
    cart={TREE:CARTS['hkrom']}
    games={key:(TREE,ALL['star'][1])}
    if key=='star':
        with patch.multiple(prior,config=config,TREE=TREE,GAMES=ALL,CARTS=CARTS,rom=rom):
            prior.cold(root,key)
    if not (root/(key+'-pins.txt')).exists():
        run(key,OUT=root,GAMES=games,CARTS=cart,seed=scene,rom=lambda _:rom('star'),
            pins_only=key!='star',record_trace=True,adapt=lambda tb:config(tb,'hkrom'))
    prior.world.display(key,OUT=root,GAMES=games,edition=1361)
    if key=='star':
        spi.checkpoint(OUT=root,CARTS=cart,cart_name=TREE,scene=key)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(key+'-'+f.name))

def streams(root):
    for key in STANDARD:
        src=PROBES/'nes-window1356' if key=='felix' else origin(key).OUT
        with patch.multiple(prior,add_masks=masks,OUT=src,TREE=TREE,GAMES=STANDARD,CARTS=CARTS):
            prior.stream(root,key)

def mcu(root,k):
    with patch.multiple(prior,config=config,TREE=TREE,GAMES=ALL,CARTS=CARTS,rom=rom):
        prior.cold(root,k)
    shutil.copyfile(PROBES/'nes-window1356/trial01'/(k+'-pins.txt'),root/(k+'-pins.txt'))
    prior.world.display(k,OUT=root,GAMES={k:(TREE,ALL[k][1])},edition=1361)

def full(root,k):
    # Regenerate a full MMC3 gameplay checkpoint on the combined core.
    dest=root/'full'
    if not (dest/TREE).exists():shutil.copytree(root/TREE,dest/TREE)
    with patch.multiple(prior,config=config,CAP=origin(k).CAP,TREE=TREE,GAMES=ALL,CARTS=CARTS,rom=rom):
        prior.play(dest,k)
    for suffix in ('-gameplay.bin','-pins.txt'):
        assert (dest/(k+suffix)).read_bytes()==(PROBES/'nes-window1356/trial01'/(k+suffix)).read_bytes()

if __name__=='__main__':
    root=OUT/sys.argv[1]
    failures=[]
    for k in sys.argv[2:]:
        try:
            if k=='registers':registers(root)
            elif k in ('star','npc','field'):star(root,k)
            elif k in SAMPLES:mcu(root,k)
            elif k=='streams':streams(root)
            elif k=='full':full(root,'kirby')
            else:
                from guards_boards1361 import guards
                guards(root,k)
            print('PASS',k,flush=True)
        except Exception:
            traceback.print_exc()
            failures.append(k)
    if failures:raise SystemExit(str(failures))
