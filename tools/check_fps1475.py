# SPDX-License-Identifier: MIT
"""Compare both linked receivers to the unmodified 256x224 PPU pixel stream."""
from board_fps1475 import BASE,OUT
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
        if key=='pressure':
            assert pair['old']['valid']=='0' and int(pair['old']['patcherr'],16)==8
        else:
            assert pair['old']['valid']=='1'
    with patch.object(q.b,'fold',fold):
        for mode in ['prior','release','debug']:
            if mode=='prior' and key=='pressure': continue
            old=mode=='prior'
            batch=[(q.fields('old'+str(i),OUT=directory,edition=1338),pattern,pix)
                   for i,(_,pattern,pix) in enumerate(frames)] if old else frames
            data,tx,cost=run(BASE/'trial' if old else OUT/'final','release' if old else mode,batch,162)
            data.update(wire=[sum(map(len,row)) for row in tx],
                        seal_section5=[int.from_bytes(next(p for p in row if p[0]==225 and p[1]==3)[27:29],'little') for row in tx])
            if mode=='release':
                result['display']=data
                reference=tx
                if 'prior' in result:assert data['pixels_sha256']==result['prior']['pixels_sha256']
            elif old:result['prior']=data
            else:
                assert data==result['display'] and reference==tx
            result[mode+'_thumb_instructions']=cost
            print(key,mode,data['pixels_sha256'],cost,data['wire'],data['seal_section5'],flush=True)
    (OUT/'final'/(key+'.json')).write_text(json.dumps(result,indent=2))


def route_test(mode):
    from check_review1468 import blocks,packet
    root=OUT/'final'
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


def full_map(mode):
    # The first attack capture has no horizontal walk. Its 32 groups,
    # mixed planes outside the duplicate row and three raw lines can
    # be consumed by the common ARM logic independently of the mapper.
    from check_review1468 import blocks,packet
    root=OUT/'final'
    ids=json.loads((root/'selectors.json').read_bytes())
    with patch.multiple(q,OUT=OUT/'attack',N=1):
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


def churn():
    # Change between actual capture samples to exhaust the 128-entry OBJ
    # cache. Equal backgrounds, unequal masks and alternating banks matter.
    frames=[]
    for key in ('jump50','attack','jump18','idle803'):
        d=OUT/key
        with patch.multiple(q,OUT=d,N=len(json.loads((d/'compare.json').read_bytes()))):
            frames.extend((q.fields('old'+str(i),OUT=d,edition=1338),pattern,pix)
                          for i,(_,pattern,pix) in enumerate(q.poses()))
    frames=frames*2
    report={}
    with patch.object(q.b,'fold',fold):
        for name,root,mode in [('baseline',BASE/'trial','release'),('final',OUT/'final','release'),('debug',OUT/'final','debug')]:
            # Both allocators see the original maps before edge extensions.
            data,tx,cost=run(root,mode,frames,162)
            report[name]=dict(pixels=data['pixels_sha256'],obj=[t['obj_tiles'] for t in data['tiles']],
                bytes=[sum(map(len,row)) for row in tx],thumb=cost)
            print(name,report[name],flush=True)
    assert len({r['pixels'] for r in report.values()})==1
    assert report['final']['obj']==report['debug']['obj']
    (OUT/'final/churn.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    for arg in sys.argv[1:]:
        if arg in ('debug','release'):route_test(arg)
        elif arg.startswith('full-'):full_map(arg[5:])
        elif arg=='churn':churn()
        else:check(arg)
