# SPDX-License-Identifier: MIT
"""Align one prefix wake with the second offer after a checked scroll."""
from pathlib import Path
import sys
from stage_nes_receipt1232 import stage as prior,once,run


def stage(src,out):
    prior(src,out)
    rt=out.with_name("nes_native_runtime165.c")
    s=rt.read_text()
    a=s.index("struct issue1229 {")
    b=s.index("static uint8_t scroll1231",a)
    job=once(s[a:b]," uint8_t phase;"," uint8_t phase;\n uint32_t receipt;")
    s=once(s[:a]+s[b:],"extern volatile int wokefromtimer;",job+"extern volatile int wokefromtimer;")
    s=once(s,"   issue1229.phase=1;","   issue1229.receipt=stamp;\n   issue1229.phase=1;")
    s=once(s," if(age<22400 && --r->status183[0]){",""" uint32_t period=22400;
 /* No borrowed timer in the sink. Only after E0 has retired this
  * generation's scroll, align the next empty poll with the end of the
  * 160-row prefix gap. Stamp and then are both checked D0 samples.
  * Limit the extension to one extra interval. If a wake loses the
  * race, return to the usual bounded polling on the next empty reply.
  * Never infer a ready bit, size or token from the predicted time. */
 if(foreground && prefix && !issue1229.rows && issue1229.serial &&
    issue1229.source==r->generation){
  /* 59040 master ticks from the first D0 return to the next CS
   * at 84 MHz. Reserve 4520 CPU cycles for receipt, ISR and dispatch.
   * A shorter SPI or different clock ratio must be remeasured. */
  uint32_t left=226400u-(then-issue1229.receipt);
  if(left>period && left<=44800u)period=left;
 }
 if(age<period && --r->status183[0]){""")
    rt.write_text(once(s,"TIM2->CNT=22400-age;","TIM2->CNT=period-age;"))


if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
