from test_cart1154 import run,display,CARTS,GAMES,rom
from replay_cart1158 import OUT,payload
import sys,struct
from test_cart1102 import seed
def turn(key):
    state=seed(key,OUT=OUT,mmc5_ram=True)
    state[20]&=~8
    regs=(OUT/(key+'.regs')).read_bytes()
    upper,last=struct.unpack('<IB',regs[-5:])
    state[270:272]=bytes([regs[6],regs[7]&3])
    state[272:284]=regs[32:44]
    state[284:288]=bytes([regs[261],regs[262],last*2+(regs[1]&3)*4+(regs[4]&3)*16+(regs[48]&3)*64,regs[259]])
    struct.pack_into('<Q',state,288,(upper<<32)|(0x3fff<<12)|((regs[260]>>7)<<1))
    return state
for key in sys.argv[1:]:
    if key!='display':
        run(key,OUT=OUT,CARTS=CARTS,GAMES={key:GAMES['zrev']},rom=lambda _:rom('zrev'),seed=lambda _:payload() if key=='slot' else turn(key),
            exrom=True,buttons=0,pins_only=key!='slot',
            adapt=(lambda tb:tb.replace("resume_fetch[0][23:8]!==checkpoint[1][15:0]","resume_fetch[0][23:0]!==24'hdcd74c")) if key=='slot' else None)
    display('slot' if key=='display' else key,OUT=OUT,name='m5z',edition=1158)
