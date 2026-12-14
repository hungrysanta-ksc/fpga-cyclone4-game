# SPDX-License-Identifier: MIT
"""Reprice the checked prefix wake after removing the prefix CS reservations."""
import sys
from pathlib import Path
from stage_nes_restore1235 import stage as prior,run,once


def stage(src,out):
    prior(src,out)
    rt=out.with_name("nes_native_runtime165.c")
    s=rt.read_text()
    i=s.index("  /* 59040 master ticks")
    j=s.index(" }\n if(age<period",i)
    # Keep the normal 22400-cycle cadence for other input and for misses.
    # Allow the previous bounded extension plus one driver + IRQ interval.
    rt.write_text(s[:i]+"""  /* Count from the CRC-checked receipt. With immediate SPI dispatch
   * the receipt is earlier than the padded estimate. Include the
   * prefix advance and a late-offer allowance, still at most 600 us
   * of extra sleep. Never consume data until D0 confirms it. */
  uint32_t left=237120u-(then-issue1229.receipt);
  if(left>period && left<=50400u)period=left;
"""+s[j:])


if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
