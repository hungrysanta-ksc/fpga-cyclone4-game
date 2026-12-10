"""Bind the MMC5-512 image to the tested release and debug links."""
from play_cart1151 import PRIOR,pad
from check_cart1151 import ARGS
from verify_cart1151 import SAMPLES,SAVE,picture,wiring
from test_cart1151 import scene
from package_cart1148 import verify_boards

if __name__=='__main__':
    verify_boards(1151,PRIOR,ARGS,SAMPLES,SAVE,picture,scene,pad,
                  routes={'m5s':'short-m5s'},variant='MMC5-512',mmc5_ram=True,
                  offsets=(),control='dq337',expected=108,end=0xb6,paired={},wiring=wiring)
