from compare_galaga1303 import *
from PIL import Image
import numpy as np,io
pal=np.array([int(col,16) for col in """
666666 002A88 1412A7 3B00A4 5C007E 6E0040 6C0600 561D00
333500 0B4800 005200 004F08 00404D 000000 000000 000000
ADADAD 155FD9 4240FF 7527FE A01ACC B71E7B B53120 994E00
6B6D00 388700 0C9300 008F32 007C8D 000000 000000 000000
FFFEFF 64B0FF 9290FF C676FF F36AFF FE6ECC FE8170 EA9E22
BCBE00 88D800 5CE430 45E082 48CDDE 4F4F4F 000000 000000
FFFEFF C0DFFF D3D2FF E8C8FF FBC2FF FEC4EA FECCC5 F7D8A5
E4E594 CFEF96 BDF4AB B3F3CC B5EBF2 B8B8B8 000000 000000
""".split()])
planes=np.unpackbits(np.frombuffer(rom('galaga').read_bytes()[-8192:],np.uint8)).reshape(512,2,8,8)
tiles=planes[:,0]+2*planes[:,1]
def raster():
    with (ROOT/'original.trace').open('rb') as f:
        for i,c,m,o in list(frames())[1200:1800]:
            j,c2,m2,t,n=map(int,f.readline().split())
            nt=np.frombuffer(f.read(2048),np.uint8).reshape(2,1024)
            assert (j,c2,m2,t,f.read(256))==(i,178,30,3007,o) and c==c2 and m==m2
            p=np.frombuffer(f.read(32),np.uint8)
            im=np.asarray(Image.open(io.BytesIO(f.read(n))).convert('RGB')).astype(int)
            ref=im[8:232] @ [65536,256,1]
            yield i,c,m,o,nt,p,ref

def bgplane(c,nt):
    y,x=np.indices((30,32))
    attr=nt[:,960+(y//4)*8+x//4]>>((y&2)*2+(x&2))&3
    bg=tiles[(nt[:,:960].astype(int)+(c&16)*16).reshape(2,30,32)]
    return np.where(bg==0,0,bg+4*attr[:,:,:,None,None]).transpose(0,1,3,2,4).reshape(480,256)

def render(c,nt,p,records):
    # Constant PPU t=0x0bbf (coarse X=31, Y=29, vertical page 1).
    # y=8 crosses into page 0. Horizontal mirroring wraps x at 256.
    bg=np.roll(bgplane(c,nt)[:224],8,axis=1)
    result=bg.copy()
    for y,row in enumerate(decode(records)):
        for _,x,a,tag,fine in reversed(row):
            pattern=tiles[tag,fine,::-1] if a&64 else tiles[tag,fine]
            for dx,col in enumerate(pattern[:256-x]):
                if col:
                    result[y,x+dx]=bg[y,x+dx] if a&32 and bg[y,x+dx] else 16+(a&3)*4+col
    return pal[p[result]]

def verify_pixels():
    mismatches=[]
    for i,c,m,o,nt,p,ref in raster():
        pic=render(c,nt,p,collect(c,m,o,True)[2])
        if np.any(pic!=ref):
            y,x=np.argwhere(pic!=ref)[0]
            mismatches.append((i,int(np.sum(pic!=ref)),int(x),int(y),hex(pic[y,x]),hex(ref[y,x])))
    print('different frames',len(mismatches),mismatches[:5])
    assert not mismatches and i==1800
    return dict(frames=600,pixels=600*256*224,errors=0)

if __name__=='__main__':
    if not (ROOT/'original.trace').exists():
        from test_galaga1302 import ref
        ref.run_script('original',rom('galaga'),'galaga1303',ROOT,disable_db=True)
    verify_pixels()
