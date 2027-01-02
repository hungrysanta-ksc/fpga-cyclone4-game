# SPDX-License-Identifier: MIT
"""Check current release/debug ROM routing, menu return and all three real save payloads."""
import json
from unittest.mock import patch
from prepare_cart1467 import OUT,CHIPS,BASE
import check_cart1465 as t
import arm_cart1465 as flash
from check_cart_state1059 import Machine

if __name__=='__main__':
    t.OUT=flash.OUT=OUT
    t.ARM=OUT/'trial'
    t.GAMES.update({'m5u':(0xf0bb7202,132,25),'cool':(0x9d406e3a,191,5),'sxu':(0x6f8906ad,134,None)})
    free=[]
    call=Machine.call
    def measured(m,*args,**kwargs):
        # Reserve an extra 664 B for the expanded receiver in the live caller.
        adj=664 if kwargs.get('live') else 0
        m.sym['__stack']-=adj
        try:
            result=call(m,*args,**kwargs)
            if adj:free.append(m.free)
            return result
        finally:m.sym['__stack']+=adj
    with patch.object(Machine,'call',measured):
        for k in t.GAMES:
            if k=='sxu':
                # sx_small uses only 5730 of the maximum 6754 state words.
                game=t.rom(t.GAMES[k][0])
                assert '2*5730' in (OUT/k/'board/nes_checkpoint_spi.sv').read_text()
                with patch.multiple(t.linked,GAMES={k:(CHIPS[k],k,5730)},rom=lambda _:game):
                    t.linked.check(t.ARM,k,trace=True)
            else:
                with patch.object(t,'OUT',BASE if k in ('cool','m5u') else OUT):
                    t.test(k)
        for mode in ['debug','release']:
            raw=t.rom(0x9d406e3a).read_bytes()
            slot=t.save(0x9d406e3a,2,1).read_bytes()[36:]
            assert t.state(191,0x9d406e3a,len(raw)-16,len(slot),root=t.ARM,mode=mode,
                has_battery=bool(raw[6]&2),gameplay=slot,header_battery=bool(raw[6]&2),check_lengths=True)==slot
            print('PASS slot 2',mode)
    print('live stack bytes remaining',min(free))
    assert min(free)>=1024
    report={mode:{chip:flash.test(mode,chip) for chip in CHIPS.values() if chip!=134} for mode in ('debug','release')}
    (OUT/'arm.json').write_text(json.dumps(dict(flash=report,live_min=min(free))))
