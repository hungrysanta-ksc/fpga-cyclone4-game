# SPDX-License-Identifier: MIT
"""Verify unchanged pixels including mixed raw and backdrop lines."""
from check_fps1472 import q,run,BASE as OLD,rom
from board_fps1473 import OUT,BASE
from unittest.mock import patch
import json,sys


def fold(parts,bank,scroll,oam,count):
    # Decode actual output, then independently render any removed row from
    # the normal BG and OAM pages. Never mask pixels with the expected color.
    if parts[7]:
        raw=set()
        if len(scroll)>1121:
            table=scroll[-249:]
            y=0
            for i in range(0,81,5):
                n=table[i]
                if not n:break
                if table[i+1]==3:raw.update(range(y,y+n))
                y+=n
            assert y==224
        parts=list(parts)
        raster=parts[4]=list(parts[4])
        mask=next((r>>36)&255 for r in raster if not (r>>49)&1 and (r>>36)&24==24)
        keep=[]
        j=0
        for y,r in enumerate(raster):
            if not (r>>49)&1:continue
            pixels=parts[7][256*j:256*(j+1)]
            j+=1
            if y in raw:keep.extend(pixels)
            else:
                assert set(pixels)=={parts[5][0]}
                raster[y]=mask<<36
        assert len(keep)==256*len(raw) and j*256==len(parts[7])
        parts[7]=keep
    return q.b.original(parts,bank,scroll,oam,count)


def compare(key,frames,board=162):
    def play(root,mode):
        lengths=[]
        def record(parts,bank,scroll,oam,count):
            lengths.append(len(scroll))
            return fold(parts,bank,scroll,oam,count)
        with patch.object(q.b,'fold',record):
            r,tx,cost=run(root,mode,frames,board)
        r['section5_lengths']=lengths
        r['e1_bytes']=[sum(len(v) for v in row if v[0]==225) for row in tx]
        return r,tx,cost
    prior,ref,old=play(BASE/'final','release')
    result={'prior_thumb_instructions':old,'display':prior}
    for m in ['release','debug']:
        report,tx,cost=play(OUT/'trial',m)
        if key=='motion':
            assert report['pixels_sha256']==prior['pixels_sha256']
            assert report['tiles']==prior['tiles']
            print(prior['section5_lengths'],report['section5_lengths'],prior['e1_bytes'],report['e1_bytes'],flush=True)
            assert sum(report['e1_bytes'])<sum(prior['e1_bytes'])
        else:assert report==prior and ref==tx
        if m=='release':result['after']=report
        else:assert result['after']==report
        result[m+'_thumb_instructions']=cost
        print(key,m,old,cost,report['pixels_sha256'],flush=True)
    (OUT/'trial'/(key+'.json')).write_text(json.dumps(result,indent=2))

def stress():
    with patch.multiple(q,OUT=BASE,N=1):
        frames=q.poses()
    p,_,_=frames[0]
    compare('ordinary',frames)
    # Original fine-Y and pattern tags, with 128 distinct positions and
    # deliberate bucket and column collisions. The image must not change.
    for i in range(128):
        pos=i*32
        y,x=divmod(pos,33)
        tag=p[0][(p[1][y]>>3)*33+x]&16383
        p[3].append((tag<<19)|(pos<<6)|(p[1][y]&7)*9)
    compare('dense',frames)
    for root in (BASE/'final',OUT/'trial'):
        runner=q.c.Trial(root,'release',q.c.layout(root,'release'))
        p[3][-1]=p[3][0]
        runner.restart([q.c.video.blocks(p,generation=1)])
        runner.uc.mem_write(runner.symbols['nes_board_id'],bytes([162]))
        runner.peer.generation=1
        runner.peer.rearmed=False
        runner.retired=True
        for _ in range(len(runner.source[0])+8):
            if not runner.call('nes_runtime165_step',[runner.runtime]):break
            assert not runner.peer.rearmed
        else:raise AssertionError('duplicate not rejected')
        assert not any(packet[0]==225 and packet[1]==3 for packet in runner.trace)
    print('duplicate: rejected')

if __name__=='__main__':
    if 'dense' in sys.argv:stress()
    if 'idle' in sys.argv:
        with patch.multiple(q,OUT=BASE,N=10):compare('idle',q.poses())
    if 'motion' in sys.argv:
        with patch.multiple(q,OUT=BASE/'motion',N=4):compare('motion',q.poses())

    if set(sys.argv)&{'fire','split'}:
        frames=[]
        pattern=rom(0x680b27f3).read_bytes()[16+524288:]
        for i in ('450','2220'):
            bits=(OLD/i/'prior/fire14-pins.txt').read_bytes().splitlines()
            pix=bytes(int(v,16) for _,_,y,x,v in map(bytes.split,bits) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
            assert len(pix)==57344
            frames.append((q.fields('fire'+i,OUT=BASE,edition=1338),pattern,pix))
        if 'fire' in sys.argv:compare('fire',frames*2,142)
        if 'split' in sys.argv:
            # Stress the same SH2U map with 32 deliberate split cells,
            # including wrap-column 32. No changes to the source colors.
            p=frames[-1][0]
            for x in range(1,33):
                y=60
                tag=p[0][(p[1][y]>>3)*33+x]&16383
                p[3].append((tag<<19)|((33*y+x)<<6)|(p[1][y]&7)*9)
            compare('split',frames[-1:],142)
            p[3].append(((p[0][(p[1][60]>>3)*33]&16383)<<19)|((33*60)<<6)|(p[1][60]&7)*9)
            compare('col0',frames[-1:],142)
