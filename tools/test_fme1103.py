"""Run actual match instructions on the core and exercise the saved scene twice."""
import struct,sys
from prepare_fme1103 import OUT,CARTS,BOARD,ROOT
from play_fme1103 import rom
import test_cart1102 as play
import loader_cart1102 as spi

def seed(key,*,OUT=OUT,frame_no=2700,work=True):
    meta,low,data=(OUT/(key+'.trace')).read_bytes().split(b'\n',2)
    frame,pc,sp,ps,a,x,y,ctrl,mask,v,t,line,dot,audio,cmd,*r=map(int,meta.split())
    assert frame==frame_no and 240<=line<=242 and len(r)==16 and mask&24 and not audio
    if not work:
        assert set(map(int,low.split()))=={0} and not r[13] and data[4384:].startswith(b'\x89PNG')
        data=data[:4384]+bytes(8192)+data[4384:]
    assert all(i<64 for i in map(int,low.split())) and data[12576:].startswith(b'\x89PNG')
    state=bytearray(21264)
    def wd(n,w):struct.pack_into('<Q',state,n*8,w)
    wd(0,5316<<32)
    wd(1,0xe000000000ea0000 | (sp<<24) | pc)
    wd(2,1|(ps<<2)|(a<<10)|(x<<18)|(y<<26)|(7<<34))
    wd(5,((ctrl>>2)&14)|((ctrl&128)>>3)|(mask<<5)|(1<<13))
    wd(7,dot | 512 | (line<<14) | (1<<26))
    wd(12,((ctrl>>2)&1)|(v<<1)|(t<<16))
    wd(20,0x87fff)
    wd(33,int.from_bytes(bytes(r[:8]),'little'))
    wd(34,(r[9]&15)|((r[10]&15)<<4)|((r[11]&15)<<8)|(r[8]<<12)|(cmd<<20)|
       ((r[12]&3)<<24)|((r[14]|r[15]<<8)<<26)|((r[13]>>7)<<42)|((r[13]&1)<<43))
    state[11024:13072]=data[:2048]
    state[8976:11024]=data[2048:4096]
    state[520:776]=data[4096:4352]
    for i,value in enumerate(data[4352:4384]):state[64+8*(i%4)+i//4]=value&63
    state[13072:21264]=data[4384:12576]
    return state

if __name__=='__main__':
    for test in sys.argv[1:] or ['play','loader','checkpoint','mapper']:
        if test=='play':
            play.run('danpei',OUT=OUT,GAMES={'danpei':('fme',)},CARTS=CARTS,seed=seed,rom=lambda _:rom())
        elif test=='loader':spi.loader('fme',OUT=OUT,CARTS=CARTS)
        elif test=='checkpoint':spi.checkpoint(OUT=OUT,CARTS=CARTS,cart_name='fme',scene='danpei')
        elif test=='mapper':spi.run('mapper',BOARD,'fme1103_tb',(ROOT/'tests/nes-functional/fme1103_tb.sv').read_text(),'cart_nrom',OUT=OUT)
        else:raise ValueError(test)
