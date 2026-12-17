# SPDX-License-Identifier: MIT
"""Run the paired 24-row client. Reconstruct each op10 independently of the receiver."""
import sys
from unittest.mock import patch
import run_nes_joint1276 as test
from run_nes_joint1277 import profile77
from stage_nes_joint1278 import ROOT,CLIENT
from check_nes_hybrid1275 import V
from run_nes_joint1276 import u16

class Verify(test.Bus):
    def __init__(self,*args):
        super().__init__(*args)
        self.history_map=[None,None]
        self.packet=None

    def exchange(self,tx,t):
        if tx[0]==225:
            b=tx[1:-2]
            if b[0]==1:self.packet=None
            if b[0]==10:
                assert not self.packet and b[1]==2 and u16(b,10)==2048
                assert u16(b,12)==len(b)-16 and u16(b,14)==0
                self.packet=b[16:]
        return super().exchange(tx,t)

class Measure(test.Timed):
    def frame(self,g):
        result=super().frame(g)
        pos=V+self.layout['nes_native_video165']['map']+2048
        actual=bytes(self.uc.mem_read(pos,1536))
        p=self.peer
        packet=p.packet
        if packet:
            assert int.from_bytes(packet[:4],'little')==g-2 and g>2 and u16(packet,4)==2048
            n=(len(packet)-8)//48
            off=u16(packet,6)
            assert n in (1,2,3) and len(packet)==8+48*n and off%2==0 and off+2*n<=64
            target=bytearray(p.history_map[g%2])
            shown=p.history_map[1-g%2]
            count=0
            for x in range(0,64,2):
                for y in range(24):
                    i=64*y+x
                    if off<=x<off+2*n:
                        j=8+(x-off)*24+2*y
                        count+=target[i:i+2]!=actual[i:i+2]
                        target[i:i+2]=packet[j:j+2]
                    else:assert target[i:i+2]==shown[i:i+2]
            assert actual==target
            result.update(columns=n,changed=count,offset=off)
        p.history_map[g%2]=actual
        return result

if __name__=='__main__':
    trial,mode,part=sys.argv[1:4]
    if len(sys.argv)>4:CLIENT=ROOT/sys.argv[4]
    with patch.object(test,'BOARD',CLIENT),patch.object(test,'Timed',Measure),patch.object(test,'Bus',Verify):
        for lead in (24,6):
            test.run(ROOT/f'{trial}-{mode}-{part}-{lead}',ROOT/trial,mode,lead,71,
                     title=part.startswith('title'),driver=profile77,version=1278)
