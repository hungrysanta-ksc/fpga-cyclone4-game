# SPDX-License-Identifier: MIT
"""The first direct scroll follows both checked cold SEALs and a CPU entry."""
from pathlib import Path
import sys
from link_nes_resume1247 import FW, receiver as prior, run, window, once, UNITS

def receiver(source,target):
    prior(source,target)
    # A ready D0 can arrive with the prefix D2 receipt. Store the timestamp
    # in the same eight bytes as the cached hint and reread status after E1.
    # D1 is non-destructive until its own checked D2. No input is dropped.
    rx=target.read_text()
    rx=once(rx,"s->at[1]==160 && !(rx[2]&1)){","s->at[1]==160){")
    rx=once(rx,"s->status183[0]=255;\n }\n block1029", "s->status183[0]=255;\n  rx[2]&=~1u; /* discard the local hint only, after verification */\n }\n block1029")
    target.write_text(rx)
    f=target.with_name("nes_native_runtime165.c")
    t=f.read_text()
    t=once(t,"static bool rebuild1246(",(FW/"nes_handoff1248.inc").read_text()+"\nstatic bool rebuild1246(")
    t=once(t,"if(!ok||nes_return_failed())","if(!ok||nes_return_failed()||(cold1246.serial==2&&!enter1248(s)))")
    t=once(t,"if(recovering1246)return rebuild1246(s);","""if(recovering1246)return rebuild1246(s);
  if(cold1246.serial==2)return direct1248(s);""")
    t=once(t,"recovering1246=false;\n if(!nes_window184_init","recovering1246=false;cold1246.serial=0;\n if(!nes_window184_init")
    t=once(t,"memcpy(p+2,&w->sent,2);","uint16_t seq=w->sent-origin1248;memcpy(p+2,&seq,2);")
    f.write_text("static unsigned short origin1248;\n"+once(t,"cold1246.serial=0;","cold1246.serial=0;origin1248=0;"))

if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=receiver,window_stage=window,
        optimize=("-flto","-flto-partition=one","-Wl,-u,nes_diag_begin,-u,nes_diag_observe,-u,nes_diag_progress,-u,nes_cf86_check094,-u,nes_checkpoint112,-u,nes_menu_classify076","-Oz"),rebuild=UNITS+("nes_sink_spi165","nes_css108","nes_cf86_session094","nes_diag_platform","nes_diag_runtime","nes_cost471","nes_menu_return","nes_checkpoint112","nes_menu076","hwinfo","crc32"),
        receiver_flags=("-Oz","-flto"),runtime_flags=("-Oz","-flto"))
