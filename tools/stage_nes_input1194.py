# SPDX-License-Identifier: MIT
"""Validate a tentative compressed map with the final collector header before metadata."""
import argparse
from pathlib import Path

from link_nes_borrow1192 import run
from nes_delta231 import once


def stage(source, destination):
    native = (source / "nes_native165.c").read_text()
    native = once(native, "if(kind==7&&index==0){", "if(kind==7&&(index==0||index==5)){")
    native = once(native, "  if(s->state!=NES_NATIVE165_IDLE)return fail(s,2);", """  bool declaration=index==5;
  if(declaration){
   if(s->state!=NES_NATIVE165_RECEIVING || s->counts[1] || gen!=s->generation ||
      version || flags)return fail(s,2);
  }else if(s->state!=NES_NATIVE165_IDLE)return fail(s,2);""")
    native = once(native, "  if(wide){", """  if(!declaration && v==UINT64_C(0x2237000000000000) && !wide && !NES_PATTERN_RAM){
   /* This phase accepts independently checked compressed map blocks only.
    * No destination bank can be prepared before the actual counts arrive. */
   uint16_t tok=s->next_token;bool valid=s->token_valid;nes_native165_reset(s);
   s->next_token=tok;s->token_valid=valid;s->generation=gen;
   s->counts[0]=1056;s->state=NES_NATIVE165_RECEIVING;return true;
  }
  if(wide){""")
    before = "  uint16_t tok=s->next_token;bool valid=s->token_valid;nes_native165_reset(s);s->next_token=tok;s->token_valid=valid;"
    native = once(native, before, """  if(declaration){
   unsigned count=g*33,received=s->at[0];
   if(received!=count){
    /* A legacy literal stores one to four words right aligned. The final
     * count is implicit in the late header. Confirm all skipped pads. */
    if(!s->last_tile || received!=((count+3)&~3u))return fail(s,36);
    unsigned pad=received-count,first=received-4;
    for(unsigned i=0;i<pad;i++)if(s->maps[first+i])return fail(s,36);
    memmove(s->maps+first,s->maps+first+pad,(4-pad)*sizeof(s->maps[0]));
    s->records-=pad;s->at[0]=count;
   }
  }else{
 """ + before + """
  }""")
    native = once(native, "  if(tag==65535){", """  if(s->state==NES_NATIVE165_RECEIVING && !s->counts[1] &&
     tag!=65535 && (tag&0xf000)!=0x1000 && tag!=0xe005 && tag!=0xe002)return fail(s,36);
  if(!s->counts[1])s->last_tile=(tag&0xf000)==0x1000 ? 1 : tag==65535 ? 0 : s->last_tile;
  if(tag==65535){""")
    destination.write_text(native)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output, receiver_stage=stage)
