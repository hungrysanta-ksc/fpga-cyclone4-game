"""Exercise a moving City Connection scene on the unchanged CNROM board."""
from play_cart1130 import OUT,GAMES,CARTS,ARGS
from test_cart1102 import seed
from test_cart1105 import test
from test_cart1115 import display

def scene(key):
    state=seed(key,OUT=OUT)
    state[2*8+4]&=~8
    return state

if __name__=='__main__':
    test('city',scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES)
    display('city',OUT=OUT,GAMES=GAMES,edition=1130)
