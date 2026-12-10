"""Compare the released plans to PPU samples and bind the two routes to the ZIPs."""
import json,struct,re
from play_cart1118 import FRAMES
from prepare_cart1118 import OUT,PRIOR,CARTS,ARGS,GAMES,rom
from test_cart1118 import scene,registers
from package_cart1104 import passed,package
from package_cart1113 import compare_picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1118-{key}','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    parts=fields(key,OUT=OUT,edition=1118)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    game=key.split('_')[0]
    _,p,c,_=CARTS[GAMES[game][0]]
    pattern=rom(game).read_bytes()[16+2**p:]
    assert len(pattern)==2**c
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({game:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,game,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    n,diff=compare_picture(OUT,key)
    assert n==57344
    result=dict(planner=plans,replay=replay,reference_pixels=n,reference_match=n-len(diff),
                differences=[(x,y,c.decode(),rgb) for x,y,c,rgb in diff])
    if key=='tmnt':
        # Keep the exact lower HUD discrepancy visible in the evidence.
        assert diff==[(243,229,b'0f','0x5ce430'),(244,229,b'0f','0x5ce430')],diff[:6]
        raw=(OUT/'scan/tmnt-raw.trace').read_bytes()
        dots=[int(x) for x in re.findall(rb'AT[0-9a-f]{4} fe 229 ([0-9]+)!',raw)]
        assert len(dots)==12 and dots[0]==238 and min(dots)<232<max(dots)
        reads={}
        for line in (OUT/(key+'-pins.txt')).read_bytes().splitlines():
            _,word,y,x,_=line.split()
            if int(y,16)==229 and int(x,16) in (231,233):
                w=int(word,16)
                assert w>>193&255==0x18
                reads[int(x,16)]=(w>>237)&0x3fffff
        assert reads=={231:0x23c3e7,233:0x23fbef}
        assert [pattern[i] for i in (0x3c3e7,0x3c3ef,0x3fbef)]==[0,0x18,0]
        result['line229']=dict(mesen_b000_fe_dots=dots,rtl_addresses=reads,
                               earlier_bank_high_plane=24,later_bank_high_plane=0)
    else:assert not diff,(len(diff),diff[:6])
    return result

def verify():
    data={}
    for key,(board,_) in GAMES.items():
        frame=FRAMES[key]
        for path,n in ((OUT,frame),(OUT/'following',frame+1)):
            assert (path/(key+'.trace')).read_bytes().startswith(f'{n} '.encode())
        raw=(OUT/(key+'-raw.trace')).read_bytes().rsplit(b'BANKTRACE',1)[1].split(b'IRQSTATE',1)[0]
        ports=sorted({addr for _,addr,_ in struct.iter_unpack('<HHB',raw) if addr>=0xb000})
        step=1 if key=='twin' else 4
        assert ports==[page*4096+i*step for page in range(11,15+int(key=='tmnt')) for i in range(4)]
        ctrl,patterns,latch=registers(key)
        initial=dict(ports=[hex(a) for a in ports],control=ctrl,registers=list(patterns),latch=latch)
        menu={}
        for kind in ('resume','load','exit','turbo'):
            menu[kind]=next(line for line in (OUT/f'{board}-{kind}.log').read_text(errors='replace').splitlines()
                            if line.startswith('PASS '))
        data[key]=dict(initial=initial,menu=menu,**render(key))
    for path,n in ((OUT,3001),(OUT/'following',3002)):
        assert (path/'tmnt_next.trace').read_bytes().startswith(f'{n} '.encode())
    data['tmnt_next']=render('tmnt_next')
    audit=json.loads((OUT/'audit-nes3.json').read_bytes())
    assert {int(r['crc32'],16) for r in audit if r['header_id']!=r['prior_id']}=={v[1] for v in GAMES.values()}
    return data

if __name__=='__main__':
    package(edition=1118,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'twin':'Stage 1 in flight, NMI 1950','tmnt':'Stage 1 combat, NMI 3000'},
            register_pass='PASS VRC',
            collections=('test','nes2','nes3'),extra=verify(),reference_dir=PRIOR.with_name("nes-cart1113"))
