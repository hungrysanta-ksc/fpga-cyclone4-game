# SPDX-License-Identifier: MIT
"""Replay 5106b981 town captures with delayed packet receipts and changing CHR.
Synthetic windows: no claim of physical wall time, game CPU or measured IRQ usage.
"""
from pathlib import Path
from unittest.mock import patch
import json,sys
import town1452_arm as wire
from town1453 import OUT as TOWN
from unicorn.arm_const import UC_ARM_REG_SP
from replay_fps1432 import layout


BASE=TOWN.parent/'candidate'
OUT=TOWN.parents[1]/'nes-window1454/village'
OUT.mkdir(parents=True,exist_ok=True)
SP=0x2003f000
SIZE=8192


class Stress(wire.Bench):
    def start(self):
        self.depth=[]
        self.peak=[]
        self.balance=0
        self.windows=[]
        super().start()

    def call(self,name,args):
        result=super().call(name,args)
        assert self.uc.reg_read(UC_ARM_REG_SP)==SP,name
        if name=='nes_runtime165_step':
            self.balance+=1
        return result

    def play_frame(self,g):
        self.peer.delay=(2,3,7,24,2,64,4,8,16)[(g-1)%9]
        pos=len(self.calls)
        self.uc.mem_write(SP-SIZE,b'\x5a'*SIZE)
        ok=super().play_frame(g)
        region=self.uc.mem_read(SP-SIZE,SIZE)
        self.depth.append(len(region.lstrip(b'\x5a')))
        assert 0<self.depth[-1]<SIZE
        self.peak.append(self.peer.max_used)
        self.windows.append(self.calls[pos:].count(0xe0))
        return ok


def samples(cycles):
    old=wire.load
    with patch.object(wire,'OUT',TOWN):
        up=[old(i) for i in range(5)]
    left=[old(i) for i in range(4)]
    # Use the same town, same CHR and visible character positions. When
    # stationary, emulate changing glyphs by writing a few visible tiles.
    assert len({f[0][1] for f in up+left})==1
    timeline=up+left+left[-1:]*6+left[::-1]+up[::-1]
    frames=[]
    sources=[]
    masks=[]
    for cycle in range(cycles):
        for x,((d,pat,pix),blocks) in enumerate(timeline):
            if 9<=x<15:
                tags=sorted({v&16383 for v in d[0]})
                altered=bytearray(pat)
                for tag in tags[1:(x-8)*3+1]:
                    altered[16*tag+1]^=0x55
                    altered[16*tag+5]^=0xaa
                pat=bytes(altered)
                pix=None
            mask=0
            if frames:
                prior=frames[-1][1]
                mask=255
                for i in range(0,len(pat),1024):
                    if pat[i:i+1024]!=prior[i:i+1024]:mask&=~(1<<((i//1024)&7))
            frames.append((d,pat,pix))
            masks.append(mask)
            sources.append(blocks)
    return frames,sources,masks


def run(root,mode,cycles,policy):
    frames,sources,masks=samples(cycles)
    old=wire.rebind
    def bind(packets,g,mask):
        return old(packets,g,masks[g-1] if mask else 0)
    runner=Stress(root,mode,layout(root,mode))
    with patch.object(wire,'rebind',bind),patch.object(wire,'Bench',return_value=runner):
        data=wire.bench(root,mode,frames,sources,policy=='page',True)
    q=runner.peer
    result=dict(frames=len(frames),balanced_calls=runner.balance,traffic=q.sent,retired=q.retired,
                peak_outstanding=max(runner.peak),high_stack=max(runner.depth),
                per_cycle_stack=[max(runner.depth[i:i+24]) for i in range(0,len(frames),24)],
                max_polls=max(runner.windows),sha=data['pixels_sha256'])
    print(root.name,mode,policy,result,flush=True)
    return result


if __name__=='__main__':
    target=BASE if sys.argv[1]=='base' else OUT.parent/sys.argv[1]
    cycles=int(sys.argv[2]) if len(sys.argv)>2 else 3
    report={}
    for mode in (('debug',) if sys.argv[1]=='long' else ('release','debug')):
        for policy in ('page','all'):
            key=mode+'-'+policy
            report[key]=run(target,mode,cycles,policy)
            assert report[key]['sha']==report.get('release-page',report[key])['sha'] and report[key]['sha']==report[mode+'-page']['sha']
    (OUT/(sys.argv[1]+'-results.json')).write_text(json.dumps(report,indent=2)+'\n')
