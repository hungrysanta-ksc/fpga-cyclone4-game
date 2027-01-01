# SPDX-License-Identifier: MIT
from check_fps1478 import q,patch,fold,OUT
from rtl_fps1476 import BASE
import json,sys,os
TRIAL=os.environ.get('NES1478_TRIAL','final')

def route_test(mode):
    from check_review1468 import blocks,packet
    root=OUT/TRIAL
    ids=json.loads((root/'selectors.json').read_bytes())
    with patch.multiple(q,OUT=BASE/'idle803',N=1):
        frames=q.poses()
    assert len(frames[0][0][2])==82
    # V47's wave field shifts source columns and is not a portable BG.
    # Retain every original sprite, put them on one fully transparent tile,
    # and independently render from the source CHR and 6-bit OAM order.
    parts,pattern,_=frames[0]
    blank=next(i for i in range(512) if not any(pattern[i*16:i*16+16]))
    parts[0]=[blank]*33
    parts[1]=[y&7 for y in range(224)]
    parts[3]=parts[7]=[]
    parts[4]=[30<<36]*224
    pixels=bytearray([parts[5][0]])*57344
    def owner(v):return ((v>>46&7)<<3)|(v>>32&7)
    for v in sorted(parts[2],key=owner,reverse=True):
        tile=((v&8191)|(v>>36&8192))*16
        top=((v>>13&511)^256)-256
        attr=v>>30&255
        x=v>>22&255
        for f in range(8):
            if not (v>>(38+f))&1:continue
            y=top+(7-f if attr&128 else f)
            assert 0<=y<224
            for dx in range(min(8,256-x)):
                bit=dx if attr&64 else 7-dx
                c=(pattern[tile+f]>>bit&1)|((pattern[tile+8+f]>>bit&1)<<1)
                if c:pixels[256*y+x+dx]=parts[5][16+4*(attr&3)+c]
    frames=[(parts,pattern,bytes(pixels))]
    result={}
    for i,k in ids.items():
        encoder=packet if k in ['v4c','jbr','m5a','x5u','m12'] else blocks
        runner=q.c.Trial(root,mode,q.c.layout(root,mode))
        with patch.object(q.c,'picture',fold),patch.object(q.c.video,'upload',q.b.masked),patch.object(q.c.video,'blocks',encoder):
            data=q.c.play(runner,int(i),frames,False,dirty_pages=[255])
        h=result[i]=data['pixels_sha256']
        assert len(set(result.values()))==1
        print(mode,k,i,h,flush=True)
    (root/(mode+'-owner.json')).write_text(json.dumps(result))


def full_map(mode):
    # The first attack capture has no horizontal walk. Its 32 groups,
    # mixed planes outside the duplicate row and three raw lines can
    # be consumed by the common ARM logic independently of the mapper.
    from check_review1468 import blocks,packet
    root=OUT/TRIAL
    ids=json.loads((root/'selectors.json').read_bytes())
    with patch.multiple(q,OUT=BASE/'attack',N=1):
        frames=q.poses()
    p=frames[0][0]
    assert len(p[0])==1056 and len(p[7])==768 and all(not (r>>15&31) for r in p[4])
    result={}
    for i,k in ids.items():
        encoder=packet if k in ['v4c','jbr','m5a','x5u','m12'] else blocks
        runner=q.c.Trial(root,mode,q.c.layout(root,mode))
        with patch.object(q.c,'picture',fold),patch.object(q.c.video,'upload',q.b.masked),patch.object(q.c.video,'blocks',encoder):
            data=q.c.play(runner,int(i),frames,False,dirty_pages=[255])
        seal=next(t for t in runner.trace if t[0]==225 and t[1]==3)
        result[i]=[data['pixels_sha256'],int.from_bytes(seal[27:29],'little')]
        print(k,i,result[i],flush=True)
    (root/(mode+'-full.json')).write_text(json.dumps(result))


def transition(mode):
    # Add one pixel to a raw line. Exercise 2 -> 3 -> 2 raw sources,
    # holding 2 on both physical banks. Both unmodified captures have
    # no V47 column translation and are valid across all input encoders.
    from check_review1468 import blocks,packet
    from check_fps1476 import sample
    root=OUT/TRIAL
    ids=json.loads((root/'selectors.json').read_bytes())
    parts,pattern,original=sample('boat')[0][8]
    middle=sample('attack')[0][0]
    assert all(not(r>>15&31) for frame in (parts,middle[0]) for r in frame[4])
    assert [i for i,r in enumerate(parts[4]) if r>>49&1]==[190,222]
    p=list(parts)
    p[7]=list(p[7])
    pix=bytearray(original)
    assert set(p[7][:256])=={p[5][0]}
    p[7][12]=pix[190*256+12]=p[5][0]^1
    frames=[(p,pattern,bytes(pix)),middle,(parts,pattern,original)]
    result={}
    for i,k in ids.items():
        encoder=packet if k in ['v4c','jbr','m5a','x5u','m12'] else blocks
        runner=q.c.Trial(root,mode,q.c.layout(root,mode))
        with patch.object(q.c,'picture',fold),patch.object(q.c.video,'upload',q.b.masked),patch.object(q.c.video,'blocks',encoder):
            data=q.c.play(runner,int(i),frames,False,dirty_pages=[255]*3)
        sizes=[int.from_bytes(t[27:29],'little') for t in runner.trace if t[0]==225 and t[1]==3]
        print(mode,k,i,sizes,flush=True)
        assert sizes==[1754]*3
        result[i]=data['pixels_sha256']
    assert len(set(result.values()))==1
    (root/(mode+'-transition.json')).write_text(json.dumps(result))


def swap(mode):
    # No wave encoding. Repeat the exact captured image with NT-X
    # toggled in the upper pane after both identities have been shown.
    from check_review1468 import blocks,packet
    from check_fps1476 import sample
    root=OUT/TRIAL
    ids=json.loads((root/'selectors.json').read_bytes())
    frame=sample('attack')[0][0]
    parts=list(frame[0])
    assert all(not (v>>15&31) for v in parts[4])
    parts[4]=[v^(1<<10) if y<192 and not (v>>49&1) else v for y,v in enumerate(parts[4])]
    frames=[frame,frame,(parts,*frame[1:])]
    result={}
    for i,k in ids.items():
        encoder=packet if k in ['v4c','jbr','m5a','x5u','m12'] else blocks
        runner=q.c.Trial(root,mode,q.c.layout(root,mode))
        with patch.object(q.c,'picture',fold),patch.object(q.c.video,'upload',q.b.masked),patch.object(q.c.video,'blocks',encoder):
            data=q.c.play(runner,int(i),frames,False,dirty_pages=[255]*3)
        result[i]=data['pixels_sha256']
        print('swap',mode,k,i,flush=True)
    assert len(set(result.values()))==1
    (root/(mode+'-swap.json')).write_text(json.dumps(result))


if __name__=='__main__':
    for mode in sys.argv[1:]:
        if mode.startswith('swap-'):
            swap(mode[5:])
        elif mode.startswith('transition-'):
            transition(mode.split('-')[1])
        else:
            route_test(mode)
            full_map(mode)
