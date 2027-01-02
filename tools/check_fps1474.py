# SPDX-License-Identifier: MIT
"""Compare both linked receivers to the unmodified 256x224 PPU pixel stream."""
from board_fps1474 import BASE,OUT
from check_fps1473 import fold,q,run
from unittest.mock import patch
import json,sys


def check(key):
    directory=OUT/key
    pairs=json.loads((directory/'compare.json').read_bytes())
    with patch.multiple(q,OUT=directory,N=len(pairs)):
        frames=q.poses()
    result={'capture':pairs,'pixels':len(frames)*57344}
    for (parts,pattern,pixels),pair in zip(frames,pairs):
        assert pair['new']['valid']=='1' and int(pair['new']['errors'],16)==0
        assert len(parts[2])==int(pair['new']['objects'])<=128
        if pair['old']['valid']=='0':
            assert int(pair['old']['errors'],16)==0x2000 and pair['old']['objects']=='128'
        else:
            assert len(parts[2])<=int(pair['old']['objects'])
    with patch.object(q.b,'fold',fold):
        for mode in ['release','debug']:
            data,tx,cost=run(OUT/'trial',mode,frames,162)
            if mode=='release':
                result['display']=data
                reference=tx
            else:
                assert data==result['display'] and reference==tx
            result[mode+'_thumb_instructions']=cost
            print(key,mode,data['pixels_sha256'],cost,flush=True)
        # Both paths accepted the second idle frame. Compare it on two
        # fresh banks to isolate duplicate rows from cache history.
        if key=='idle803':
            before=q.fields('old1',OUT=directory,edition=1338)
            after,pattern,pixels=frames[1]
            assert pairs[1]['old']['valid']=='1'
            same=result['cold_comparison']={}
            for revision,parts,root in [('1473',before,BASE),('1474',after,OUT)]:
                sample,tx,cost=run(root/'trial','release',[(parts,pattern,pixels)],162)
                same[revision]=dict(pixels_sha256=sample['pixels_sha256'],objects=len(parts[2]),
                                    obj_tiles=sample['tiles'][0]['obj_tiles'],
                                    e1_e9_bytes=sum(map(len,tx[0])),thumb_instructions=cost)
            assert same['1473']['pixels_sha256']==same['1474']['pixels_sha256']
            assert same['1473']['obj_tiles']>same['1474']['obj_tiles']
    (OUT/'trial'/(key+'.json')).write_text(json.dumps(result,indent=2))


def route_test(mode):
    from check_review1468 import blocks,packet
    root=OUT/'trial'
    ids=json.loads((root/'selectors.json').read_bytes())
    with patch.multiple(q,OUT=OUT/'idle803',N=1):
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


if __name__=='__main__':
    for arg in sys.argv[1:]:
        if arg in ('debug','release'):route_test(arg)
        else:check(arg)
