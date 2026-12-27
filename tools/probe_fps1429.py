# SPDX-License-Identifier: MIT
"""Drive the linked debug logger with synthetic ticks and real packets."""
from struct import unpack
from wire_galaga1304 import Trial,W,blocks
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0
from measure_fps1427 import layout
from decode_cart1155 import peaks1309
from prepare_fps1429 import ARM
from series_fps1429 import seq,extra
import json


def check(ticks,gaps,expected,followers):
    with extra():
        sample=seq.source(2006)[0]
    m=Trial(ARM,'debug',layout(ARM,'debug'))
    m.restart([blocks(sample,generation=i+1) for i in range(len(gaps))])
    m.uc.mem_write(m.symbols['nes_board_id'],b'\x81')
    # Apply the tick on the return instruction of the harness callback.
    m.uc.hook_add(UC_HOOK_CODE,lambda uc,*_:uc.reg_write(UC_ARM_REG_R0,tick),
                  begin=W-14,end=W-14)
    pc=m.symbols['ptrcache']
    count=0xff980000
    m.uc.mem_write(pc+4*1856,count.to_bytes(4,'little'))
    for i,(tick,dt) in enumerate(zip(ticks,gaps,strict=True),1):
        count=(count+dt*84000)&0xffffffff
        m.uc.mem_write(0xe0001004,count.to_bytes(4,'little'))
        assert m.play_frame(i)
    data=m.uc.mem_read(pc,7616)
    assert unpack('<2I',data[1861*4:1863*4])==(len(expected),followers)
    rows=peaks1309(data,lambda v:v/84000,1310)
    assert [(v['frame'],v['gap_ms']) for v in rows]==[(i,gaps[i-1]) for i in expected]
    return expected


if __name__=='__main__':
    gaps=[49,45,49,49,16,33,46,15,32]+[50]*8
    result=dict(cap=check([1599]+[1600]*16,gaps,[3,4,5,*range(7,16)],0),
                tail=check([5399,5400,5401,5402],[49]*4,[1,2,3],0),
                partial=check([1700]*3,[45,46,48],[2,3],1),
                empty=check([1599,1600,5400],[55,45,55],[],0))
    (ARM/'probe.json').write_text(json.dumps(result))
    print(result)
