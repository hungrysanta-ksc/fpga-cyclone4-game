# SPDX-License-Identifier: MIT
"""Hold pre-1387 geometry and codec fixed for a receiver-only regression check."""
from feedback_fps1384 import inputs
from replay_fps1387 import measure,BASE,OUT
import json,sys

def regress(arm):
    records=[]
    for end in (-1470,2779,2873):
        seq,slots,d=inputs(end)
        for mode in ('debug','release'):
            for delay in (7000,19000):
                row=dict(frame=end,mode=mode,delay=delay)
                for label,fw in [('before',BASE),('after',arm)]:
                    v=measure(fw,mode,seq,slots,d,delay,arm/'reference'/f'{label}-{mode}-{end}-{delay}')
                    row[label]=v
                    print(end,mode,delay,label,v['input']['d0_between'],v['input']['d1_to_confirm_us'],v['consumer'],flush=True)
                for field in ('payloads','tile_order'):
                    assert row['before'][field]==row['after'][field],field
                records.append(row)
                (arm/'reference.json').write_text(json.dumps(records,indent=2))
if __name__=='__main__':regress(OUT/sys.argv[1])
