# SPDX-License-Identifier: MIT
"""Build the metadata receiver for the direct-window experiment."""
from pathlib import Path
import sys
from stage_nes_input1195 import stage as legacy,run,once


def stage(source,out):
    legacy(source,out)
    s=out.read_text()
    s=once(s,"bool declaration=index==5,early_maps=false;", """bool declaration=index==5,early_maps=false;
  /* 2238 declares no ARM map. Never pass missing words to the slot search.
   * Keep the actual row bound until the RAW directory replaces last_tile. */
  bool direct=declaration && version==4;
  if(direct)version=0;""")
    s=once(s,"if(received!=count){","""if(direct){
    if(received || s->records || s->next_kind || e || p!=1 || wide || NES_PATTERN_RAM)
      return fail(s,36);
   }else if(received!=count){""")
    s=once(s,"s->counts[0]=(uint16_t)(g*33);","s->counts[0]=direct?0:(uint16_t)(g*33);")
    s=once(s,"s->last_tile=early_maps?","s->last_tile=direct?g:early_maps?")
    assert s.count("s->counts[0]/33u")==2
    s=s.replace("s->counts[0]/33u","(s->counts[0]?s->counts[0]/33u:s->last_tile)")
    s=once(s,"if(!finish_tiles1023(s))","if(s->counts[0] && !finish_tiles1023(s))")
    out.write_text(s)


if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
