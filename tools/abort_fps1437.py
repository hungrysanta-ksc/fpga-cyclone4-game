# SPDX-License-Identifier: MIT
"""Interrupt the first post-request map or the first column and restart cold."""
import json
from prepare_fps1437 import ARM, OUT, MODES
from package_fps1427 import sha, FIRMWARE
from scroll_fps1433 import fixture, packet_rows
from wire_nes_hybrid1275 import W
from replay_fps1432 import Trial, layout, play


class Interrupt(Trial):
    def transfer(self,uc,addr,size,userdata):
        before=len(self.trace)
        super().transfer(uc,addr,size,userdata)
        if self.cut in ('left','turn') and len(self.trace)>before:
            tx=self.trace[-1]
            if tx[0]==233:
                self.request=True
            if self.request and tx[0]==225 and tx[2]==2:
                assert tx[1]==(10 if self.cut=='left' else 2)
                uc.mem_write(W-8,b'\0')
                self.cut='rejected'


def main():
    cases=fixture()
    results={}
    for mode in MODES:
        m=Interrupt(ARM,mode,layout(ARM,mode))
        for key,frames in [('left',cases['left'][:3]),('turn',cases['turn'][18:28])]:
            control=play(m,0x84,frames)
            tx=m.trace[:]
            m.restart(m.source)
            m.uc.mem_write(m.symbols['nes_board_id'],b'\x84')
            m.peer.delay=2
            for g in range(1,len(frames)):
                assert m.play_frame(g)
            at=len(m.trace)
            m.request=False
            m.cut=key
            assert not m.play_frame(len(frames)) and m.cut=='rejected' and m.request
            rows=packet_rows(m.trace[at:])
            assert len(rows)==(32 if key=='left' else 12)
            assert play(m,0x84,frames)==control and m.trace==tx
            results.setdefault(mode,{})[key]=len(rows)
    assert results['debug']==results['release']
    report=dict(rows=results,firmware={m:sha((ARM/m/FIRMWARE).read_bytes()) for m in MODES})
    (OUT/'abort-pan.json').write_bytes(json.dumps(report,indent=2).encode())


if __name__=='__main__':
    main()
