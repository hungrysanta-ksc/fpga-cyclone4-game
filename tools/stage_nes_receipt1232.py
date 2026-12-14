# SPDX-License-Identifier: MIT
"""Reuse the validated POP receipt as the first empty prefix status."""
import sys
from pathlib import Path
from stage_nes_handoff1231 import stage as prior,once,run


def stage(src,out):
    prior(src,out)
    # The nonempty response still owns the original positive cache. A
    # failed CRC/token or a COMMIT must never open a service interval.
    out.write_text(once(out.read_text(),
        " t[3]=nes_cost471_now();\n block1029", """ t[3]=nes_cost471_now();
 if(s->state==NES_NATIVE165_RECEIVING && !s->counts[1] &&
    s->at[1]==160 && !(rx[2]&1)){
  memcpy(s->status183+4,t+3,4);
  s->status183[0]=255;
 }
 block1029"""))

    # The new CS slot is 94 master clocks later. Spend 300 ARM clocks
    # of that allowance on the validated receipt and runtime return.
    rt=out.with_name("nes_native_runtime165.c")
    rt.write_text(once(rt.read_text(),"age>2900","age>3200"))

if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
