"""Gate both builds on bus conflict checks, scene replay and actual ARM plans."""
import json
import re
import struct
from PIL import Image
from prepare_cart1111 import OUT,PRIOR,ARGS,CARTS,GAMES,rom
from test_cart1111 import scene
from package_cart1104 import package,passed
from plan_cart1106 import fields,execute

def reference():
    raw=rom('friday').read_bytes()
    data=(OUT/'reference/friday-raw.trace').read_bytes().rsplit(b'BANKTRACE',1)[1]
    events=list(struct.iter_unpack('<HHBB',data))
    assert len(events)==4119
    for frame,addr,cpu,bus in events:
        assert frame<2400 and 0x8000<=addr<=0xffff
        assert cpu==bus==raw[16+addr-0x8000]
    pages=sorted({e[2]&e[3]&15 for e in events})
    assert pages==[0,1,2,3,5,7,11,12] and scene('friday')[264]==events[-1][2]==0
    assert (OUT/'friday.trace').read_bytes()==(OUT/'reference/friday.trace').read_bytes()
    return dict(writes=len(events),pages=pages,conflicting_data=0)

def picture():
    im=Image.open(OUT/'following/friday.png').convert('RGB')
    rgb={15:(0,0,0),48:(255,254,255),0:(102,102,102),49:(192,223,255),
         21:(183,30,123),26:(12,147,0),22:(181,49,32),20:(160,26,204),
         28:(0,124,141),38:(254,129,112),39:(234,158,34),54:(254,204,197),40:(188,190,0)}
    n=0
    bad=[]
    for sample in (OUT/'friday-pins.txt').read_bytes().splitlines():
        _,_,line,dot,color=sample.split()
        x,y=int(dot,16)-2,int(line,16)
        if 8<=y<232 and 0<=x<256:
            assert (y-8)*256+x==n
            if rgb[int(color,16)]!=im.getpixel((x,y)):
                bad.append((x,y,int(color,16),im.getpixel((x,y))))
            n+=1
    assert n==224*256 and not bad,(n,len(bad),bad[:5])
    return n

def verify():
    replay=passed('replay-1111-friday','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    assert (OUT/'friday.trace').read_bytes().startswith(b'2400 ')
    assert (OUT/'following/friday.trace').read_bytes().startswith(b'2401 ')
    banks=int(re.search(r'# BANK checks=(\d+)',(OUT/'friday-vsim.log').read_text(errors='replace'))[1])
    assert banks>=2
    pins=passed('count-cn128','PASS CN128 loader 163840 accepted bytes',OUT)
    parts=fields('friday',OUT=OUT,edition=1111)
    plans={m:execute(OUT,m,'friday',parts,CARTS=CARTS,GAMES=GAMES) for m in ('debug','release')}
    assert plans['debug']==plans['release'] and plans['debug']['valid']==1 and plans['debug']['plans']
    audit=json.loads((OUT/'audit-nes2.json').read_bytes())
    assert [r['crc32'] for r in audit if r['header_id']!=r['prior_id']]==['38dcf231']
    return dict(replay=replay,planner=plans,reference_ppu_pixels=picture(),pin_checks=pins,
                bank_trace=reference(),rtl_conflict_samples=banks)

if __name__=='__main__':
    package(edition=1111,OUT=OUT,PRIOR=PRIOR,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS,
            descriptions={'friday':'Outdoor gameplay beside the cabin, frame 2400'},
            reference_dir=OUT.parent/'nes-cart1104',extra=verify())
