# SPDX-License-Identifier: MIT
"""Allow a checked STOP at the second SEAL / direct-entry boundary."""
from pathlib import Path
import sys
from link_nes_handoff1248 import receiver as prior, once, run, window, UNITS

def receiver(source,target):
    prior(source,target)
    f=target.with_name("nes_native_runtime165.c")
    t=f.read_text()
    # The last full receipt and the first scroll still belong to the cold
    # window. A stale normal window is not evidence for a second STOP.
    t=once(t,"if(!ok||nes_return_failed()||(cold1246.serial==2&&!enter1248(s)))return fail(s,NES_RUNTIME165_DISPLAY);",
           """if(!ok||nes_return_failed())return fail(s,NES_RUNTIME165_DISPLAY);
 if(cold1246.serial==2&&!enter1248(s))return stop1246(s);""")
    t=once(t,"w=&s->transport;\n /* status_flags", "w=recovering1246?&cold1246.window:&s->transport;\n /* status_flags")
    t=once(t,"if(recovering1246||w->error!=4","if(w->error!=4")
    # Non-offloaded FatFs warns over UART on every >512-byte call.
    # Service the runtime guard before each sector. CRC remains incremental across PRG.
    for pattern in (() if '--control' in sys.argv else ("at+=1024","buf,1024))","buf,1024,tab")):
        t=once(t,pattern,pattern.replace("1024","512"))
    f.write_text(t)

if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=receiver,window_stage=window,
        optimize=("-flto","-flto-partition=one","-Wl,-u,nes_diag_begin,-u,nes_diag_observe,-u,nes_diag_progress,-u,nes_cf86_check094,-u,nes_checkpoint112,-u,nes_menu_classify076","-Oz"),rebuild=UNITS+("nes_sink_spi165","nes_css108","nes_cf86_session094","nes_diag_platform","nes_diag_runtime","nes_cost471","nes_menu_return","nes_checkpoint112","nes_menu076","hwinfo","crc32"),
        receiver_flags=("-Oz","-flto"),runtime_flags=("-Oz","-flto"))
