"""Local replay only. No ROMs, screenshots or event dumps are checked in."""
from probe_exrom1086 import games,run_script
from prepare_exrom1096 import OUT as PREV
from PIL import Image,ImageDraw
from collections import Counter

OUT=PREV.with_name("nes-cart1097")
GAMES=("danpei2","knight2","knight3")
def read(name):
    with (OUT/(name+".trace")).open("rb") as f:
        while line:=f.readline():
            k,*v=line.split()
            if k==b'F':
                pic=Image.frombytes("RGB",(128,120),f.read(128*120*3))
                assert f.read(1)==b'\n'
                yield int(v[0]),pic
            else:
                assert k==b'W'
                yield int(v[0]),tuple(int(x,10 if i<2 else 16) for i,x in enumerate(v[1:]))

def overview(name):
    pics=[];writes=Counter()
    for frame,item in read(name):
        if isinstance(item,tuple):
            if 0<=item[0]<240:writes[item[2]]+=1
        else:pics.append((frame,item))
    image=Image.new("RGB",(8*128,134*((len(pics)+7)//8)))
    draw=ImageDraw.Draw(image)
    for i,(f,p) in enumerate(pics):
        x=i%8*128;y=i//8*134
        image.paste(p,(x,y));draw.text((x,y+120),str(f))
    image.save(OUT/(name+".png"))
    print(name,len(pics),writes,flush=True)

def pins():
    d=OUT/"pins"
    d.mkdir(exist_ok=True)
    for name,start in (("knight2",1500),("knight3",4140),("danpei2",540)):
        run_script(name,games()[name],"exrom1097_pins",d,PRESS="false" if name=="danpei2" else "true",START=start)

def bus():
    d=OUT/"bus"
    d.mkdir(exist_ok=True)
    for name,start in (("knight2",1500),("knight3",4140),("danpei2",540)):
        run_script(name,games()[name],"exrom1097_bus",d,PRESS="false" if name=="danpei2" else "true",START=start)

if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    for name in GAMES:
        run_script(name,games()[name],"exrom1097",OUT,PRESS="false" if name=="danpei2" else "true",STOP=7200 if name=="knight3" else 3600)
        overview(name)
    bus()
    pins()
