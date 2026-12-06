"""Validate both final links and add only the VRC7b board to the existing SD roots."""
from play_cart1150 import PRIOR,pad
from check_cart1150 import ARGS
from verify_cart1150 import SAMPLES,SAVE,picture,wiring
from test_cart1150 import scene
from package_cart1148 import verify_vrc

if __name__=='__main__':
    verify_vrc(1150,PRIOR,ARGS,SAMPLES,SAVE,picture,scene,pad,
               routes={'vrc7b':'fit-vrc7b'},variant='VRC7b',
               offsets=(0,8),control='tiny221',expected=107,end=0xb5,paired={'tiny2':119},wiring=wiring,
               register_pages={8:(0,8),9:(0,),**{p:(0,8) for p in range(10,15)}})
