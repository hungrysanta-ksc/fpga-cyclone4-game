"""Validate both final links and add only the VRC4b board to the existing SD roots."""
from play_cart1149 import PRIOR,pad
from check_cart1149 import ARGS
from verify_cart1149 import SAMPLES,SAVE,picture,wiring
from test_cart1149 import scene
from package_cart1148 import verify_vrc

if __name__=='__main__':
    verify_vrc(1149,PRIOR,ARGS,SAMPLES,SAVE,picture,scene,pad,
               routes={'vrc4b':'address-vrc4b'},variant='VRC4b',
               offsets=(0,1,2,3),control='gradius17',expected=106,end=0xb4,paired={},wiring=wiring)
