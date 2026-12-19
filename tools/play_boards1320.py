"""Use the same four 1319 checkpoints and capture the three 128 KiB games."""
import shutil
from prepare_boards1320 import OUT
import play_boards1319 as prev
from play_cart1105 import CARTS as boards, GAMES as games, FRAMES as frames
from play_cart1102 import capture

rom=prev.rom
CAP=OUT/'captures'
SMALL={k:g for k,g in games.items() if g[0]=='m4sc'}
GAMES=SMALL|prev.GAMES
CARTS={'m4sc':boards['m4sc']}|prev.CARTS
FRAMES={k:frames[k] for k in SMALL}|prev.FRAMES


if __name__=='__main__':
    (CAP/'following').mkdir(parents=True,exist_ok=True)
    for i,path in enumerate((CAP,CAP/'following')):
        for k in prev.GAMES:
            for ext in ('.trace','.png'):
                shutil.copyfile(prev.CAP/path.relative_to(CAP)/(k+ext),path/(k+ext))
        for key in SMALL:
            capture(key,FRAMES[key]+i,OUT=path,rom=rom)
    capture('joe-start',600,OUT=CAP,rom=lambda _:rom('joe'))
