# SPDX-License-Identifier: MIT
"""Invalidate both banks on faults in the newly allowed second pre-SEAL loan."""
import json
from check_nes_hybrid1275 import W,REGS
from replay_fps1421 import ARM,OUT,stream,scenes

class Interrupted(stream.Trial):
    def transfer(self,uc,pc,size,data):
        op=uc.mem_read(uc.reg_read(REGS[1]),1)[0]
        if op==225 and uc.mem_read(uc.reg_read(REGS[1])+1,1)[0]==3:
            self.sealed=True
        if (self.cut in ('crc','stop_loan','token') and not self.sealed
                and self.cursor==4 and self.index==1 and op==209):
            self.spoil=self.cut
            self.cut='rejected'
            if self.spoil=='stop_loan':uc.mem_write(W-8,bytes(1))
        super().transfer(uc,pc,size,data)

    def play_frame(self,g):
        self.sealed=False
        return super().play_frame(g)

def test(mode):
    r=Interrupted(ARM,mode,stream.layout(ARM,mode))
    def cold():
        r.restart(scenes('ten'))
        r.spoil=None
        r.uc.mem_write(r.symbols['nes_board_id'],b'\xa4')
        assert r.play_frame(1) and r.play_frame(2)
        return r.trace.copy()
    ref=cold()
    for fault in ('crc','token','stop_loan'):
        r.cut=fault
        # Trial also checks fault latch, stale maps, empty resident history and no EA.
        assert not r.play_frame(3)
        assert r.cut=='rejected' and not r.sealed and r.calls.count(234)==2
        assert cold()==ref
        print('PASS',mode,fault,flush=True)
    return dict(crc=True,token=True,stop=True,cold=True)

if __name__=='__main__':
    proof={m:test(m) for m in ('debug','release')}
    (OUT/'faults.json').write_text(json.dumps(proof,indent=2))
