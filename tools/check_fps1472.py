# SPDX-License-Identifier: MIT
"""Re-run identical frames through linked code and compare against PPU pixels."""
from rtl_fps1472 import OUT,BASE
from nes_library1458 import rom
import check_supply1470 as q
from unittest.mock import patch
from unicorn import UC_HOOK_BLOCK
import json,sys

def run(root,mode,frames,board=162):
    counts=[0]
    class Trial(q.c.Trial):
        def __init__(self,*args):
            self.unmetered=True
            super().__init__(*args)
            def block(uc,addr,size,data):
                self.count(uc,addr,size,data)
                counts[0]+=self.insns
                self.insns=0
            self.insns=0
            start=self.uc.emu_start
            def emu(*a,**kw):
                if kw.get('count')==4000000:kw['count']=30000000
                return start(*a,**kw)
            self.uc.emu_start=emu
            self.uc.hook_add(UC_HOOK_BLOCK,block)
    play=q.c.play
    def mapped(runner,unused,*args,**kw):return play(runner,board,*args,**kw)
    with patch.object(q.c,'play',mapped),patch.object(q.c,'Trial',Trial),patch.object(q,'N',len(frames)):
        report,tx=q.linked(root,mode,frames)
    return report,[[p for p in row if p[0] in (225,233)] for row in tx],counts[0]

def compare(key,frames,board=162):
    prior,ref,old=run(BASE/'trial','release',frames,board)
    result={'prior_thumb_instructions':old,'display':prior}
    for m in ['release','debug']:
        report,tx,cost=run(OUT/'final',m,frames,board)
        if key=='motion':
            assert report['pixels_sha256']==prior['pixels_sha256']
            assert report['warm_map_bytes']<prior['warm_map_bytes']
            if m=='release':result['after']=report
            else:assert result['after']==report
        else:assert report==prior and ref==tx
        result[m+'_thumb_instructions']=cost
        print(key,m,old,cost,report['pixels_sha256'],flush=True)
    (OUT/'final'/(key+'.json')).write_text(json.dumps(result,indent=2))

def stress():
    with patch.multiple(q,OUT=OUT,N=1):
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
    for root in (BASE/'trial',OUT/'final'):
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
    if 'motion' in sys.argv:
        with patch.multiple(q,OUT=OUT/'motion',N=4):compare('motion',q.poses())

    if set(sys.argv)&{'fire','split'}:
        frames=[]
        pattern=rom(0x680b27f3).read_bytes()[16+524288:]
        for i in ('450','2220'):
            bits=(BASE/i/'prior/fire14-pins.txt').read_bytes().splitlines()
            pix=bytes(int(v,16) for _,_,y,x,v in map(bytes.split,bits) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
            assert len(pix)==57344
            frames.append((q.fields('fire'+i,OUT=OUT,edition=1338),pattern,pix))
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
