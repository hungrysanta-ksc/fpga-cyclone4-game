# SPDX-License-Identifier: MIT
"""First-latch sensitivity control. Partial D0 is injected only in the ARM model."""
from arm_nes_prefix1237 import Prefix, bind, load, source, irq, r, v


class Miss(Prefix):
    """Poll 1000 ticks earlier. The first latch precedes offer by 68 ticks."""
    def begin(self,g,bus,delay,point):
        super().begin(g,bus,delay,point)
        t,u,tx,rx=bus[0]
        stub=rx[1:2]+b"\x02"+rx[3:5]+b"\x00\xf0"
        self.bus.appendleft((t-1000,u-1000,tx,b"\x00"+stub+bytes([v.crc(stub,8)])))
        assert self.step() and len(self.transactions)==self.index+1
        assert not self.sent and not self.uc.mem_read(r.RECEIVER+8982,1)[0]


def missed(mode,p):
    bind()
    video,buses,_,bench,states=load(source(mode,p),p)
    c=Miss(video,*irq())
    pins={}
    for g,bus in buses.items():
        row=c.issue(g,bus,mode,bench[g][1],states[g])
        assert row[0]==(208,218000) and row[1][0]==208 and row[2][0]==209
        offered=states[g][0][2]-bench[g][1]
        assert row[0][1]+303<offered<row[1][1]+303
        assert row[5][0]==225 and row[8][0]==224
        pins[g]=row
    return pins
