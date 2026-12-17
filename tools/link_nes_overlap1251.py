# SPDX-License-Identifier: MIT
"""Keep all CRC coverage. Pair byte updates in the cold sector path only."""
from pathlib import Path
import sys
from link_nes_rejoin1249 import receiver as base,once,run,window,UNITS

def receiver(source,target):
    base(source,target)
    f=target.with_name("nes_native_runtime165.c")
    t=f.read_text()
    assert t.count("crc_block1247(")==5
    assert t.count(",buf,512,tab)")==4
    t=once(t," while(n--)c=(c>>8)^tab[(uint8_t)(c^*p++)];",""" /* All four callers validate whole sectors. */
 const uint8_t *end=p+n;
 do {
  c=(c>>8)^tab[(uint8_t)(c^p[0])];
  c=(c>>8)^tab[(uint8_t)(c^p[1])];
  p+=2;
 } while(p!=end);""")
    f.write_text(t)

if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=receiver,window_stage=window,
        optimize=("-flto","-flto-partition=one","-Wl,-u,nes_diag_begin,-u,nes_diag_observe,-u,nes_diag_progress,-u,nes_cf86_check094,-u,nes_checkpoint112,-u,nes_menu_classify076","-Oz"),rebuild=UNITS+("nes_sink_spi165","nes_css108","nes_cf86_session094","nes_diag_platform","nes_diag_runtime","nes_cost471","nes_menu_return","nes_checkpoint112","nes_menu076","hwinfo","crc32"),
        receiver_flags=("-Oz","-flto"),runtime_flags=("-Oz","-flto"))
