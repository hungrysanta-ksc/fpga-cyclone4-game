# SPDX-License-Identifier: MIT
"""Assemble the fixed scroll transfer directly on an empty output window."""
import binascii
from pathlib import Path
import sys
from stage_nes_issue1229 import stage as prior,once,run


def stage(src,out):
    prior(src,out)
    rt=out.with_name("nes_native_runtime165.c")
    s=once(rt.read_text(),"struct issue1229 {",'#include "crc.h"\nstruct issue1229 {')
    s=once(s,"   uint8_t p[37]={2,5};","""   /* Only the fixed section-5 scroll can take this path. The window
    * is empty, so no poll or second copy into the generic TX is needed. */
   if(!w->initialized || w->error)return fail(s,NES_RUNTIME165_DISPLAY);
   uint8_t tx[40]={0xe1,2,5},rx[40];
   uint8_t *p=tx+1;""")
    seed=binascii.crc_hqx(bytes([0xe1,2,5]),65535)
    s=once(s,"   if(!nes_window184_enqueue(w,p,sizeof p))return fail(s,NES_RUNTIME165_DISPLAY);",
           """   uint16_t crc=crc_xmodem_block(%d,tx+3,35);
   tx[38]=(uint8_t)(crc>>8);tx[39]=(uint8_t)crc;
   if(!w->guard(w->ctx))return fail(s,NES_RUNTIME165_SERVICE);
   if(!w->transfer(w->ctx,tx,rx,sizeof tx))return fail(s,NES_RUNTIME165_DISPLAY);
   ++w->sent;w->ever_sent=true;memcpy(w->last,p,10);""" % seed)
    rt.write_text(s)


if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
