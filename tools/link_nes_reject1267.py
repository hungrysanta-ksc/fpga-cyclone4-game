# SPDX-License-Identifier: MIT
"""Preserve the first rejected D0, then sample status without a POP or restart."""
import link_nes_launch1266 as base
from pathlib import Path
import sys

def stage(src,dest):
    original(src,dest)
    code=dest.read_text()
    needle=" if(!status(rx))return fail(s,21);"
    assert code.count(needle)==1
    # Last 60 bytes of the retained trace. Write only on terminal failure,
    # before stack-backed receiver state is revoked. No SD access in RUN.
    code=code.replace(needle, """ if(!status(rx)){
  _Static_assert(sizeof *log900p==7616 && __builtin_offsetof(struct log900,other)==7556,"D0 trace");
  unsigned char *p=(unsigned char *)&log900p->other;
  memset(p,0,60);
  memcpy(p,"D067",4);
  memcpy(p+4,rx,8);
  memcpy(p+12,&s->generation,2);
  memcpy(p+14,&s->next_token,2);
  p[16]=s->state;p[17]=s->patch_count;
  memcpy(p+18,&s->records,2);
  memcpy(p+20,s->at,sizeof s->at);
  /* Retry the observation only. E0 with zero trailing bytes cannot
   * release the restart fence. No data from either reply is accepted. */
  if(fn(ctx,status_request876,p+32,8)){
   p[40]=1;
   memset(tx,0,20);tx[0]=0xe0;
   if(fn(ctx,tx,rx,20)){
    memcpy(p+41,rx+1,19);
    p[40]=2;
   }
  }
  return fail(s,21);
 }""")
    dest.write_text(code)

original=base.stage
def link(dest):
    base.stage=stage
    try:base.link(dest,"debug")
    finally:base.stage=original
if __name__=="__main__":link(Path(sys.argv[1]))
