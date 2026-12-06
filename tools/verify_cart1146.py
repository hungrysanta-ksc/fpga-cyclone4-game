from compare_cart120 import index,render
from play_cart1146 import *
SAMPLES={'yoshi':[3,35,98],'shen':[3,13,31]}
SAVE={'yoshi':35,'shen':31}

def picture(key,*,blank_chr=False):
    game=next(g for g in GAMES if key.startswith(g))
    pattern=rom(game).read_bytes()[16+131072:]
    if blank_chr:pattern=bytes(len(pattern))
    return render(OUT,key,1146,OUT,CARTS,GAMES[game],pattern)
if __name__=='__main__':
    for key in sys.argv[1:]:
        print(key,str(picture(key))[:620],flush=True)
