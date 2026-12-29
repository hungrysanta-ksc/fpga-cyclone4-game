# SPDX-License-Identifier: MIT
"""Feed the same slot and selectively hold SEAL. Model credits, not elapsed time."""
from unittest.mock import patch
import json
from prepare_cart1448 import ARM,BASE,OUT,PRIOR,MODES
from check_nes_hybrid1275 import W,REGS
from metrics_lag1447 import observed
import replay_cart1446 as bench
from replay_cart1446 import cpu

class Hold(cpu.Trial):
    def start(self):
        self.pending_ack=False
        super().start()
        self.after=[]
        self.rounds=[]
        self.receipts=[]
        self.stop_after=0
        exchange=self.peer.exchange
        def intercept(tx,at):
            rx=exchange(tx,at)
            if tx[:2]==b'\xe1\x03':
                self.pending_ack=True
                self.after.append([])
                self.rounds.append([])
                self.receipts.append([])
                if self.peer.generation>=3:
                    _,data=self.peer.pending[-1]
                    assert data[0]==3
                    self.peer.pending[-1]=(at+self.hold,data)
            elif self.pending_ack:
                if tx[0]==224:
                    self.rounds[-1].append(self.after[-1].count(210))
                    if rx[7:9]==b'\x01\x03' and int.from_bytes(rx[15:17],'little')==self.peer.generation:
                        self.receipts[-1].append(at)
                        self.pending_ack=False
            return rx
        self.peer.exchange=intercept

    def transfer(self,uc,addr,size,user):
        op=uc.mem_read(uc.reg_read(REGS[1]),1)[0]
        if self.pending_ack:
            self.after[-1].append(op)
            assert op!=211 # no next COMMIT ahead of the checked ACK
        super().transfer(uc,addr,size,user)
        if self.pending_ack and self.stop_after and self.peer.generation==3 and op==210 and self.after[-1].count(210)==self.stop_after:
            uc.mem_write(W-8,b'\x00')
            self.cut='rejected'

def test(arm,mode,f):
    m=Hold(arm,mode,cpu.layout(arm,mode))
    result={}
    for delay in (2,68,120):
        m.hold=delay
        data=cpu.play(m,199,[f]*5,mark_unchanged=False,dirty_pages=[255,0,0,0,0])
        assert all(len(v)==1 for v in m.receipts)
        runs=[r.count(210) for r in m.after]
        print(arm.parent.name,mode,delay,runs,m.rounds[2][:5],flush=True)
        result[str(delay)]=dict(loaned=runs,pixels_cgram=data['pixels_sha256'],first_polls=m.rounds[2][:5],polls=len(m.rounds[2]))
        if delay==120:
            assert m.rounds[2][:5]==([7,9,11,13,15] if arm==BASE else [7,11,15,19,21])
            assert m.rounds[2][0]==7
        assert runs[-1]==0
        if delay==2:assert runs[2:4]==[7,7]
    if arm==ARM:
        blocks=m.source
        for fault in ('identity','stop18'):
            m.restart(blocks)
            m.uc.mem_write(m.symbols['nes_board_id'],b'\xc7')
            assert m.play_frame(1) and m.play_frame(2)
            if fault=='identity':m.cut=fault
            else:m.stop_after=18
            assert not m.play_frame(3) and m.cut=='rejected'
            if fault=='stop18':assert m.after[2].count(210)==18
            m.restart(blocks)
            m.uc.mem_write(m.symbols['nes_board_id'],b'\xc7')
            assert m.play_frame(1) and m.play_frame(2)
            result[fault]=True
    return result

def main():
    with patch.object(bench,'OUT',PRIOR):f=bench.frame('laga-new')
    summary={}
    for arm in (BASE,ARM):
        a,b=(test(arm,mode,f) for mode in MODES)
        assert a==b
        summary[arm.parent.name]=a
    assert len({v[k]['pixels_cgram'] for v in summary.values() for k in ('2','68','120')})==1
    assert summary[ARM.parent.name]['2']==summary[BASE.parent.name]['2']
    for delay in ('68','120'):
        a,b=(summary[path.parent.name][delay] for path in (BASE,ARM))
        assert b['polls']<a['polls'] and b['loaned'][2]>=a['loaned'][2]
    for mode in MODES:
        assert observed(ARM/mode,199)==observed(BASE/mode,199)
    (OUT/'lag-loans.json').write_text(json.dumps(summary,indent=2)+'\n')
    print('PASS LAG limited loans, STOP, identity, cold restart')
if __name__=='__main__':main()
