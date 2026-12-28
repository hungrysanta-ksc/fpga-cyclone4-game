# SPDX-License-Identifier: MIT
"""Invalidate the generation at the first checked column offer, then restart cold."""
import json
from prepare_fps1435 import ARM, OUT, MODES
from package_fps1427 import sha, FIRMWARE
from scroll_fps1433 import fixture, packet_rows
from wire_nes_hybrid1275 import W
from replay_fps1432 import Trial, layout, play, video


class Interrupt(Trial):
    def transfer(self,uc,addr,size,userdata):
        before=len(self.trace)
        super().transfer(uc,addr,size,userdata)
        if self.cut=='prefix' and len(self.trace)>before:
            if self.trace[-1][:2]==bytes([225,10]):
                uc.mem_write(W-8,b'\0')
                self.cut='rejected'


def main():
    results={}
    frames=fixture()['turn'][:25]
    for mode in MODES:
        m=Interrupt(ARM,mode,layout(ARM,mode))
        control=play(m,0x84,frames)
        blocks=m.source
        accepted=m.trace[:]
        for cut in ('prefix','stop','identity'):
            m.restart(blocks)
            m.uc.mem_write(m.symbols['nes_board_id'],b'\x84')
            m.peer.delay=2
            for i in range(1,len(frames)):
                assert m.play_frame(i)
            at=len(m.trace)
            m.cut=cut
            # Trial.play_frame checks both stale masks, the resident bitmap
            # and the absence of a successful final receipt on this branch.
            assert not m.play_frame(len(frames))
            rows=packet_rows(m.trace[at:])
            assert {12,13,14}<=rows
            if cut=='prefix':
                assert len(rows)==32 and m.cut=="rejected"
            assert play(m,0x84,frames)==control and m.trace==accepted
            results.setdefault(mode,{})[cut]=len(rows)
            print(mode,cut,len(rows),flush=True)
    assert results['debug']==results['release']
    report=dict(cut_rows=results,generation=len(frames),cold_replay=True,
                firmware={m:sha((ARM/m/FIRMWARE).read_bytes()) for m in MODES})
    (OUT/'abort.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
