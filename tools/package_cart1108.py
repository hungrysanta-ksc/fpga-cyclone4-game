"""Gate the two archives on message capture, blank-row safety and gameplay."""
from PIL import Image
from package_cart1104 import package,passed
from prepare_cart1108 import OUT,PRIOR,CARTS,GAMES,ARGS
from test_cart1108 import scene
from plan_cart1106 import fields,execute

def verify():
    def replay(name,valid):
        lines=passed('replay-'+name,'PASS replay normal=',OUT)
        assert lines[-1].endswith('valid='+str(int(valid))),lines
        log=(OUT/f'replay-{name}-vsim.log').read_text(errors='replace')
        capture=next(l[2:] for l in log.splitlines() if l.startswith('# CAPTURE '))
        assert ('errors=0000000' if valid else 'errors=0040000') in capture,capture
        return capture
    checks={k:replay(k,v) for k,v in [('1107-star',False),('1108-star',True),('1108-field',True),
                                      ('1108-third',False),('1108-spot',True)]}
    assert fields('field',OUT=OUT,edition=1108)==fields('star',OUT=PRIOR,edition=1107)
    assert (OUT/'star.trace').read_bytes().startswith(b'2390 65453 ')
    assert (OUT/'npc/star.trace').read_bytes().startswith(b'4160 65453 ')
    checks.update({k:replay(k,v) for k,v in [('1107-npc',False),('1108-npc',True)]})
    return dict(checks=checks,field_unchanged=True,select=compare('star',OUT,1144),
                village=compare('npc',OUT/'npc',1079),
                scope='Mesen SELECT and village dialogue from the same slot vs NES PPU. Capture and linked planners tested separately.')

def compare(key,folder,expected_white):
    pins=(OUT/(key+'-pins.txt')).read_bytes().splitlines()
    scan=[[] for _ in range(224)]
    for line in pins:
        _,_,y,x,c=line.split()
        y=int(y,16)-8
        if 0<=y<224 and 2<=int(x,16)<=257:
            scan[y].append(int(c,16))
    assert all(len(row)==256 for row in scan)
    im=Image.open(folder/'star.png').convert('RGB')
    white=0
    for y in range(64):
        for x in range(256):
            pixel=im.getpixel((x,y+8))
            assert pixel in ((255,254,255),(0,0,0))
            assert scan[y][x]==(48 if pixel[0] else 15),(x,y,pixel)
            white+=bool(pixel[0])
    assert white==expected_white
    parts=fields(key,OUT=OUT,edition=1108)
    assert len(parts[4])==224 and len(parts[5])==64
    raw,blank=[],[]
    for y,d in enumerate(parts[4]):
        if d>>49&1:
            offset=(d>>50&7)*256
            assert scan[y]==parts[7][offset:offset+256]
            raw.append(y+8)
        elif d>>36&255==0:
            assert scan[y]==[parts[5][(d>>44&31)*32]]*256
            blank.append(y+8)
    if key=='star':
        assert len(blank)==14 and raw==[184,189,221]
        spot=fields('spot',OUT=OUT,edition=1108)
        desc=spot[4][185-8]
        assert 185 in blank and desc>>49&1 and spot[7][(desc>>50&7)*256+31]==48
    links={m:execute(OUT,m,'star-'+key,parts,CARTS=CARTS,GAMES=GAMES) for m in ('debug','release')}
    assert links['debug']==links['release'] and links['debug']['valid']==1 and links['debug']['plans']
    return dict(pins=len(pins),planner=links,blank=blank,raw=raw,
                reference_message_pixels=64*256,white=white)

if __name__=='__main__':
    package(edition=1108,OUT=OUT,PRIOR=PRIOR,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS,
            descriptions={'star':'Chapter 1 map slot, SELECT, frame 2390'},
            reference_dir=OUT.parent/'nes-cart1104',replace_boards=True,extra=verify())
