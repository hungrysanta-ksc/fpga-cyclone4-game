"""Require native gameplay, active CHR RAM samples and both firmware links."""
import csv
import json
import struct
from PIL import Image
from prepare_cart1110 import OUT,PRIOR,ARGS,CARTS,GAMES,rom
from test_cart1110 import scene
from package_cart1104 import package,passed
from plan_cart1106 import fields,execute

def reference():
    raw=rom('duck').read_bytes()
    data=(OUT/'reference/duck-raw.trace').read_bytes().rsplit(b'BANKTRACE',1)[1]
    events=list(struct.iter_unpack('<HHBB',data))
    assert len(events)==44556
    for frame,addr,cpu,bus in events:
        assert frame<2400 and 0xc000<=addr<=0xffff
        assert cpu==bus==raw[16+15*16384+(addr&16383)]
    pages=sorted({e[2]&15 for e in events})
    assert len(pages)==10 and scene('duck')[264]==events[-1][2]==5
    assert (OUT/'duck.trace').read_bytes()==(OUT/'reference/duck.trace').read_bytes()
    return dict(writes=len(events),pages=pages,conflicting_data=0)

def picture():
    im=Image.open(OUT/'following/duck.png').convert('RGB')
    rgb={15:(0,0,0),32:(255,254,255),16:(173,173,173),33:(100,176,255),
         25:(56,135,0),12:(0,64,77),34:(146,144,255),7:(86,29,0),
         24:(107,109,0),49:(192,223,255),39:(234,158,34),22:(181,49,32)}
    n=changes=scroll=0
    patterns=set()
    bad=[]
    for sample in (OUT/'duck-pins.txt').read_bytes().splitlines():
        _,v,line,dot,color=sample.split()
        # This scene splits via $2005, without a visible $2006 address
        # write. Check scroll_access separately from native_addr_write.
        sample_bits=int(v,16)
        extra=sample_bits>>326
        scroll+=sample_bits&1
        changes+=(extra>>8)&1
        patterns.add(extra&255)
        x,y=int(dot,16)-2,int(line,16)
        if 8<=y<232 and 0<=x<256:
            assert (y-8)*256+x==n
            if rgb[int(color,16)]!=im.getpixel((x,y)):
                bad.append((x,y,int(color,16),im.getpixel((x,y))))
            n+=1
    assert n==224*256 and not bad,(n,len(bad),bad[:5])
    assert (changes,scroll,len(patterns))==(0,3,225),(changes,scroll,len(patterns))
    return dict(matching_pixels=n,address_change_samples=changes,scroll_samples=scroll,distinct_bus_values=len(patterns))

def verify():
    with (OUT/'route-uorom/sram.tsv').open() as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    corners=sorted({r['corner'] for r in rows})
    assert len(corners)==3
    for c in corners:
        assert {(r['group'],r['check']) for r in rows if r['corner']==c}=={
            ('input','setup'),('input','hold'),('output','setup'),('output','hold')}
    replay=passed('replay-1110-duck','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    assert (OUT/'duck.trace').read_bytes().startswith(b'2400 ')
    assert (OUT/'following/duck.trace').read_bytes().startswith(b'2401 ')
    parts=fields('duck',OUT=OUT,edition=1110)
    plans={m:execute(OUT,m,'duck',parts,CARTS=CARTS,GAMES=GAMES) for m in ('debug','release')}
    assert plans['debug']==plans['release'] and plans['debug']['valid']==1 and plans['debug']['plans']
    audit=json.loads((OUT/'audit-nes2.json').read_bytes())
    assert [r['crc32'] for r in audit if r['header_id']!=r['prior_id']]==['2c0bab06']
    return dict(replay=replay,planner=plans,reference_ppu=picture(),
                bank_trace=reference(),sram_corners=corners)

if __name__=='__main__':
    package(edition=1110,OUT=OUT,PRIOR=PRIOR,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS,
            descriptions={'duck':'Niagara Falls stage, gameplay NMI at frame 2400'},
            reference_dir=OUT.parent/'nes-cart1104',extra=verify(),fit_prefix='route-')
