# SPDX-License-Identifier: MIT
"""Refresh an expired, unissued scroll reservation. Reset menu mailboxes before release."""
from link_nes_trace1270 import base,stage as trace,original,Path,sys

CHECK="""
bool recheck1272(struct nes_native165 *r,nes_native165_transfer_fn fn,void *ctx){
 uint8_t *rx=r->status183;
 if(!fn(ctx,status_request876,rx,8))return false;
 if(!status(rx)||((rx[3]<<8)|rx[4])!=r->next_token)
  return REJECT1272;
 /* No POP. If the next D1 is already ready, service it immediately
  * after E1. Otherwise resume normal polling with no stale timestamp. */
 r->ready183=rx[2]&1;
 return true;
}
"""

def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)

def stage(src,dest):
    debug="debug" in src.parts
    (trace if debug else original)(src,dest)
    reject="reject1270(r,30,fn,ctx,rx)" if debug else "fail(r,30)"
    dest.write_text(dest.read_text()+CHECK.replace("REJECT1272",reject))
    p=dest.with_name("nes_native_runtime165.c")
    code=p.read_text()
    note="""
    unsigned char *log=(unsigned char *)&log900p->other;
    memcpy(log,"S272",4);
    memcpy(log+4,&age,4);
    memcpy(log+8,&r->generation,2);
    memcpy(log+10,&r->next_token,2);
    log[12]=issue1229.phase;
    log[13]=0;
""" if debug else ""
    code=replace(code,"if(age>7200)return fail(s,NES_RUNTIME165_DEADLINE);","""if(age>7200){
    /* Nothing has been transmitted on E1. Reacquire once using a checked
     * D0. A failed refresh is terminal, never repeat E1, D2 or D3. */
    extern bool recheck1272(struct nes_native165 *,nes_native165_transfer_fn,void *);
    """+note+"""
    if(!recheck1272(r,transfer,s))return fail(s,NES_RUNTIME165_RECEIVE);
    """+("log[13]=1+r->ready183;" if debug else "")+"""
   }else""")
    code=replace(code,"}else\n   if(!issue1229.phase && age>3200)","}else if(!issue1229.phase && age>3200)")
    p.write_text(code)
    # Clear the two mailboxes during reset. Do not erase a READDIR
    # command sent by the 65816 between RDY and the first ARM poll.
    main=(src/"main.c").read_text()
    main=replace(main,"    snes_reset(0);\n\n/* Since", """    if(nes_menu_diagnostic_pending()){
      snes_set_snes_cmd(0);
      snes_set_mcu_cmd(0);
    }
    snes_reset(0);

/* Since""")
    main=replace(main,"      snescmd_writebyte(MCU_CMD_RDY,","      snes_set_mcu_cmd(0);\n      snescmd_writebyte(MCU_CMD_RDY,")
    dest.with_name("main.c").write_text(main)
    snes=(src/"snes.c").read_text()
    snes=replace(snes,"uint8_t menu_main_loop() {\n  uint8_t cmd = 0;\n  snes_set_mcu_cmd(0);","uint8_t menu_main_loop() {\n  uint8_t cmd = 0;")
    dest.with_name("snes.c").write_text(snes)

def link(out,mode):
    g=base.run.__globals__
    old=g["link"]
    def staged(*args,**kwargs):
        kwargs["staged_units"]+=("main","snes")
        return old(*args,**kwargs)
    g["link"]=staged
    base.stage=stage
    try:base.link(out,mode)
    finally:g["link"]=old;base.stage=original

if __name__=="__main__":link(Path(sys.argv[1]),sys.argv[2])
