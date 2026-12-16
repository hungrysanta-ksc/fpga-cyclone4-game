# SPDX-License-Identifier: MIT
"""Record the rejecting response before the common STOP, never retry a POP."""
import link_nes_launch1266 as base
from pathlib import Path
import sys

TRACE="""
static __attribute__((noinline)) bool reject1270(struct nes_native165 *s, unsigned code,
 nes_native165_transfer_fn fn,void *ctx,const uint8_t *raw){
 _Static_assert(sizeof *log900p==7616 && __builtin_offsetof(struct log900,other)==7556,"trace");
 unsigned char *p=(unsigned char *)&log900p->other;
 unsigned char tx[20]={0xe0},rx[20];
 memset(p,0,60);
 memcpy(p,"T270",4);
 p[4]=code;
 memcpy(p+5,raw+1,7);
 memcpy(p+12,&s->generation,2);
 memcpy(p+14,&s->next_token,2);
 p[16]=s->state;p[17]=s->patch_count;
 memcpy(p+18,&s->records,2);
 memcpy(p+54,s->at+1,6);
 if(fn(ctx,status_request876,rx,8)){
  memcpy(p+20,rx+1,7);p[53]=1;
  if(fn(ctx,tx,rx,20)){
   memcpy(p+27,rx+1,19);p[53]=2;
   tx[0]=0x73;
   if(fn(ctx,tx,rx,8)){memcpy(p+46,rx+1,7);p[53]=3;}
  }
 }
 return fail(s,code);
}
"""
original=base.stage
def stage(src,dest):
    original(src,dest)
    code=dest.read_text()
    at=code.index("bool nes_native165_poll(")
    code=code[:at]+TRACE+code[at:]
    for k in (21,24,25,26,27,28):
        # Leave transport errors alone. A failed transfer has no reply.
        raw="s->status183" if k==28 else "rx"
        needle=f"return fail(s,{k});"
        i=code.rindex(needle)
        code=code[:i]+f"return reject1270(s,{k},fn,ctx,{raw});"+code[i+len(needle):]
    for part,k in (("tx,rx",24),("tx,rx",26),("status_request876,s->status183",28),("status_request876,rx",27)):
        token=f"if(!fn(ctx,{part},8)||!status("
        i=code.index(token,code.index("bool nes_native165_poll("))
        code=code[:i]+f"if(!fn(ctx,{part},8))return fail(s,{k});\n if(!status("+code[i+len(token):]
    dest.write_text(code)

def link(root):
    base.stage=stage
    try:base.link(root,"debug")
    finally:base.stage=original

if __name__=="__main__":link(Path(sys.argv[1]))
