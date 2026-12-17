# SPDX-License-Identifier: MIT
"""Apply the foreground timer and cooperative output yield to the row/count gap."""
from pathlib import Path
import sys
from stage_nes_rows1227 import stage as prior,once,run


def stage(src,out):
    prior(src,out)
    rt=out.with_name("nes_native_runtime165.c")
    s=once(rt.read_text()," if(r->state!=NES_NATIVE165_IDLE || r->ready183 || !r->status183[0])return true;",
""" /* Only a complete prefix before COUNTS may borrow the idle timer.
  * A positive cached reply always takes priority. No timer in output wait. */
 bool prefix=r->state==NES_NATIVE165_RECEIVING && !r->counts[1] && r->at[1]==160;
 if((r->state!=NES_NATIVE165_IDLE && !prefix) || r->ready183 || !r->status183[0])return true;""")
    s=once(s,"if(s->prefetch_left && r->state!=NES_NATIVE165_COMPLETE && first1217(r,false)){",
"""if(s->prefetch_left && r->state!=NES_NATIVE165_COMPLETE){
   if(!first1217(r,false))return check(ctx);""")
    rt.write_text(s)


if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
