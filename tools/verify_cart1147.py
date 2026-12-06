from compare_cart120 import index,render
from play_cart1147 import *
from test_cart1102 import seed

SAMPLES={'rash':[20,27,38,46]}
SAVE={'rash':46}
def picture(key,*,blank_chr=False):
    game=next(g for g in GAMES if key.startswith(g))
    pattern=seed(key,OUT=OUT/'following')[784:8976]
    if blank_chr:pattern=bytes(8192)
    return render(OUT,key,1147,OUT,CARTS,GAMES[game],pattern)
if __name__=='__main__':
    for key in sys.argv[1:]:
        print(key,str(picture(key))[:620],flush=True)
