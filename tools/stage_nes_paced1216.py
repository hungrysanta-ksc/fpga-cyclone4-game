# SPDX-License-Identifier: MIT
"""Cooperative first-block pacing for the 1215 linked receiver."""
from pathlib import Path
import sys
from stage_nes_direct1215 import stage as prior, run, once


def stage(source,out):
    prior(source,out)
    s=out.read_text()
    # The status cache is dead only between consumed/reset and the new header.
    # Expire on either elapsed time or a bounded number of tight calls.
    s=once(s," uint8_t tx[259],rx[259];",""" uint8_t tx[259],rx[259];
 if(s->state==NES_NATIVE165_IDLE && !s->ready183 && s->status183[0]){
  uint32_t since;
  memcpy(&since,s->status183+4,4);
  if((uint32_t)(nes_cost471_now()-since)<16384u){
   --s->status183[0];
   return true; /* yield to STOP, display and other SPI work */
  }
  s->status183[0]=0;
 }""")
    s=once(s," if(!(rx[2]&1))return true;",""" if(!(rx[2]&1)){
  if(s->state==NES_NATIVE165_IDLE){
   uint32_t since=nes_cost471_now();
   memcpy(s->status183+4,&since,4);
   s->status183[0]=128;
  }
  return true;
 }""")
    assert s.count("s->state=NES_NATIVE165_IDLE;")==2
    s=s.replace("s->state=NES_NATIVE165_IDLE;","{s->state=NES_NATIVE165_IDLE;s->status183[0]=0;}")
    out.write_text(s)


if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
