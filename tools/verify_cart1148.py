from compare_cart120 import index,render
from play_cart1148 import *
SAMPLES={'crisis':[3,16],'tiny':[3,17],'paro':[3,19]}
SAVE={k:v[-1] for k,v in SAMPLES.items()}

def picture(key,*,blank_chr=False):
    game=next(g for g in GAMES if key.startswith(g))
    pattern=rom(game).read_bytes()[16+(1<<CARTS[GAMES[game][0]][1]):]
    if blank_chr:pattern=bytes(len(pattern))
    return render(OUT,key,1148,OUT,CARTS,GAMES[game],pattern)
if __name__=='__main__':
    for key in sys.argv[1:]:
        print(key,str(picture(key))[:620],flush=True)
