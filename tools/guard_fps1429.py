# SPDX-License-Identifier: MIT
"""Placement-only stress: keep the picture fixed and vary the first PPU Y hint."""
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
import json
import measure_fps1427 as video
from series_fps1429 import seq,extra
from prepare_fps1429 import ARM,MODES
from wire_galaga1304 import R,Trial,words


def guard(job):
    board,mode=job
    with extra():
        src,pattern,rgb=seq.source(2006)
        first=src[4][0]
        assert (first>>5)&31==0
    hints=[29,15]+[0,29,15]*17+[29,0,15]*17+[30,0,31,29,0,29]
    bias=[0,0]
    for i in range(17):
        bias.extend([2*i,2*i+2,2*i+2])
    for i in range(17,0,-1):
        bias.extend([2*i,2*i-2,2*i-2])
    bias.extend([0,0,0,0,-2,0])

    def sample(i):
        parts=src[:]
        parts[4]=[first|(hints[i]<<5)]+src[4][1:]
        return parts,pattern,rgb

    class Observe(Trial):
        def play_frame(self,g):
            self.uc.mem_write(self.symbols['nes_board_id'],bytes([board]))
            ok=super().play_frame(g)
            if ok:
                assert words(self,R+6028,1)==hints[g-1]+1
                assert words(self,R+6029,1)==bias[g-1]%256
            return ok

    with patch.multiple(video,Trial=Observe,source=sample):
        assert sum(1 for _ in video.replay(ARM,mode,range(len(hints))))==len(hints)
    # Stop or corrupt the reply on the first edge, then restart from
    # cold. Trial also checks both stale masks and rejected ownership.
    hints[:3]=[15,0,29]
    bias[:3]=[0,0,2]
    m=Observe(ARM,mode,video.layout(ARM,mode))
    for fault in ('stop','identity'):
        m.restart([video.blocks(sample(i)[0],generation=i+1) for i in range(3)])
        assert m.play_frame(1) and m.play_frame(2)
        before=m.trace.copy()
        m.cut=fault
        assert not m.play_frame(3)
        m.restart([video.blocks(sample(i)[0],generation=i+1) for i in range(3)])
        assert words(m,R+6028,2)==0
        assert m.play_frame(1) and m.play_frame(2) and m.trace==before and m.play_frame(3)
    result=dict(board=board,mode=mode,frames=len(hints),cold_after=['stop','identity'])
    print(result,flush=True)
    return result


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool:
        checks=list(pool.map(guard,[(b,m) for b in (0x81,0xa7) for m in MODES]))
    (ARM/'guards.json').write_text(json.dumps(checks,indent=2))
