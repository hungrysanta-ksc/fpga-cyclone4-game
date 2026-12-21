# SPDX-License-Identifier: MIT
"""Use the same checkpoint seed, pad and ROM on both sides of the merge."""
import sys,shutil,traceback
from prepare_boards1355 import OUT,TREE,LARGE,SMALL
from play_boards1355 import CAP,GAMES,CARTS,scene,rom,pad
from test_boards1311 import run,display,change
import loader_cart1102 as spi

SAMPLES={'wai':'wai35','twin':'twin30'}


def play(root,game,old=False):
    name,crc=GAMES[game]
    small=int(name=='vrc2a')
    key=SAMPLES[game]
    if old:
        root=root/'legacy'
        if not (root/name).exists():shutil.copytree(SMALL if small else LARGE,root/name)
    tree=name if old else TREE
    def adapt(tb):
        if old:
            return tb if small else change(tb,'.cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid),','')
        cfg=f".vrc_small(1'b{small}),"
        tb=change(tb,'nes_probe core(','nes_probe core('+cfg)
        return change(tb,'nes_rom_early service(','nes_rom_early service('+cfg)
    frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
    args={key:(tree,crc)}
    run(key,OUT=root,GAMES=args,CARTS={tree:CARTS[name]},seed=scene,rom=lambda _:rom(game),adapt=adapt,
        record_trace=True,pins_only=old,buttons=pad(game,frame))
    if not old:
        spi.checkpoint(OUT=root,CARTS={tree:CARTS[name]},cart_name=tree,scene=key)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(key+'-'+f.name))
    display(key,OUT=root,GAMES=args,edition=1355)
    print('PASS',game,'legacy' if old else 'merged',flush=True)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    failures=[]
    for kind in sys.argv[2:] or ['check','stream','full','wai','twin','old-wai','old-twin']:
        try:
            if kind=='check':
                from diff_boards1355 import compare,boot
                for name in CARTS:
                    compare(root,name)
                    boot(root,name)
                    print('PASS guards',name,flush=True)
            elif kind=='stream':
                from diff_boards1355 import stream
                for game in GAMES:
                    stream(root,game)
            elif kind=='full':
                from diff_boards1355 import full_load
                for name in CARTS:
                    full_load(root,name)
            else:play(root,kind.split('-')[-1],kind.startswith('old-'))
        except Exception:
            traceback.print_exc()
            failures.append(kind)
    if failures:raise SystemExit(str(failures))
