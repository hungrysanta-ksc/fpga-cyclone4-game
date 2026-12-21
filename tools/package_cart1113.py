"""Check the actual MMC5 stage capture and ROM inventory before packaging."""
import json,struct
from PIL import Image
from prepare_cart1113 import OUT,PRIOR,ARGS,CARTS,GAMES
from test_cart1113 import scene
from package_cart1104 import passed,package
from plan_cart1106 import fields,execute

def compare_picture(OUT=OUT,key='castle',*,reconstructed=None):
    image=Image.open(OUT/'following'/(key+'.png')).convert('RGB')
    # Mesen 2C02 RGB values in NES color-index order.
    palette={i:int(color,16) for i,color in enumerate(("""
    666666 002A88 1412A7 3B00A4 5C007E 6E0040 6C0600 561D00
    333500 0B4800 005200 004F08 00404D 000000 000000 000000
    ADADAD 155FD9 4240FF 7527FE A01ACC B71E7B B53120 994E00
    6B6D00 388700 0C9300 008F32 007C8D 000000 000000 000000
    FFFEFF 64B0FF 9290FF C676FF F36AFF FE6ECC FE8170 EA9E22
    BCBE00 88D800 5CE430 45E082 48CDDE 4F4F4F 000000 000000
    FFFEFF C0DFFF D3D2FF E8C8FF FBC2FF FEC4EA FECCC5 F7D8A5
    E4E594 CFEF96 BDF4AB B3F3CC B5EBF2 B8B8B8 000000 000000
    """).split())}
    n=0
    mismatches=[]
    for sample in (OUT/(key+'-pins.txt')).read_bytes().splitlines():
        _,_,line,dot,color=sample.split()
        x,y=int(dot,16)-2,int(line,16)
        if 8<=y<232 and 0<=x<256:
            assert (y-8)*256+x==n
            v=int.from_bytes(bytes(image.getpixel((x,y))),'big')
            if reconstructed is not None:color=f'{reconstructed[n]:02x}'.encode()
            if palette.get(int(color,16))!=v:mismatches.append((x,y,color,hex(v)))
            n+=1
    return n,mismatches

def picture(OUT=OUT,key='castle'):
    n,mismatches=compare_picture(OUT,key)
    assert n==57344 and not mismatches,(len(mismatches),mismatches[:6])
    return n

def registers(key):
    from collections import Counter
    raw=(OUT/'reference'/(key+'.trace')).read_bytes().rsplit(b'HISTORY',1)[1].split(b'\x89PNG')[0]
    writes=list(struct.iter_unpack('<HHB',raw))
    def values(reg):
        return dict(Counter(f'{v:02x}' for _,a,v in writes if a==reg))
    return dict(nt_map=values(0x5105),chr_high=values(0x5130),work_bank=values(0x5113),
                irq=values(0x5204),exram=sum(a>=0x5c00 for _,a,v in writes),
                nonzero_exram=sum(a>=0x5c00 and v!=0 for _,a,v in writes))

def verify():
    assert (OUT/'castle.trace').read_bytes().startswith(b'2400 ')
    assert (OUT/'following/castle.trace').read_bytes().startswith(b'2401 ')
    replay=passed('replay-1113-castle','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    parts=fields('castle',OUT=OUT,edition=1113)
    plans={m:execute(OUT,m,'castle',parts,CARTS=CARTS,GAMES=GAMES) for m in ('debug','release')}
    assert plans['debug']==plans['release'] and plans['debug']['valid']==1 and plans['debug']['plans']
    survey=registers('castle')
    assert {'44','e4'}<=set(survey['nt_map']) and survey['exram']
    wiring=json.loads((OUT/'wiring.json').read_bytes())
    assert set(wiring)=={r['crc32'] for r in json.loads((OUT/'audit-nes3.json').read_bytes())}
    return dict(nes3_wiring=wiring,replay=replay,planner=plans,reference_pixels=picture(),mesen_writes=survey)

if __name__=='__main__':
    package(edition=1113,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'castle':'Stage 1 at NMI 2400'},words=2785,fit_prefix='fit-d-',
            collections=('test','nes2','nes3'),extra=verify())
