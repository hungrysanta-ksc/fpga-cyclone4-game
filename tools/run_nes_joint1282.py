# SPDX-License-Identifier: MIT
"""Log scheduled CHR requests and grants alongside the exact E9 and op7 transactions."""
import sys,csv,json
from pathlib import Path
from unittest.mock import patch
from stage_nes_joint1282 import ROOT,parent,variant_for
import run_nes_joint1281 as old

class Trace(old.Trace):
    def __init__(self,*args):
        self.grants=[]
        super().__init__(*args)
    def next_rom(self,t):
        done=super().next_rom(t)
        self.grants.append((self.generation,self.accepted,round(t),round(done)))
        return done
    def close(self):
        path=Path(self.fp.name)
        super().close()
        with path.with_name('grants.csv').open('w',newline='') as f:csv.writer(f).writerows(self.grants)

def mismatch(folder,src,board):
    # Hold op7 behind map while a CRC-correct but changed token arrives.
    test=old.test
    class Fault(Trace):
        sent_pair=False
        changed=False
        def exchange(self,tx,t):
            rx=super().exchange(tx,t)
            if self.generation==43:
                if tx[0]==233 and self.accepted==2:
                    assert len(self.jobs)==1 and not self.changed
                    self.sent_pair=True
                elif tx[0]==232 and self.sent_pair:
                    assert not self.changed and rx[6]
                    b=bytearray(rx)
                    b[14]^=1
                    b[19]=test.crc(b[1:19],8)
                    self.changed=True
                    return bytes(b)
                elif tx[0]==225:assert tx[1] not in (7,3)
            return rx
    class Rejected(Exception):pass
    class Arm(old.Clocked):
        def call(self,name,args):
            ok=super().call(name,args)
            if name=='nes_runtime165_step' and self.peer.generation==43 and not ok:
                assert self.peer.changed and not self.peer.rearmed
                state=bytes(self.uc.mem_read(self.symbols['nes_plan215'],30))
                assert state[8:10]==bytes([6,1]) and state[2:4]==bytes([43,0]),state.hex()
                raise Rejected(state.hex())
            return ok
    with patch.object(test,'BOARD',board),patch.object(test,'Timed',Arm),patch.object(test,'Bus',Fault),patch.object(old.prev,'LUA',old.prev.LUA+old.CHECK):
        try:test.run(folder,src,'release',24,43,driver=old.profile77,version=1278)
        except Rejected as exc:status=str(exc)
        else:raise AssertionError('mutated descriptor passed')
    assert len((folder/'records.jsonl').read_text().splitlines())==42
    with (folder/'cpu.csv').open() as fp:
        assert not any(g=='43' and (k=='ppu' or (k=='ack' and a.startswith('0103'))) for g,t,v,l,k,a in csv.reader(fp))
    (folder/'rejected.json').write_text(json.dumps(dict(arm_error=status,frame=947)))

def main(trial,mode,part):
    arm,_,client=trial.partition('+')
    src=old.PREV/'B03' if arm=='base' else ROOT/arm/variant_for(arm)/'B03'
    board=parent.ROOT/client if client else parent.BASE/'held02'
    if mode=='mismatch':return mismatch(ROOT/part,src,board)
    with patch.object(old,'ROOT',ROOT),patch.object(old,'Trace',Trace):
        old.main(trial,mode,part,src,board)

if __name__=='__main__':main(*sys.argv[1:4])
