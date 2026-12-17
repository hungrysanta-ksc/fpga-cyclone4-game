# SPDX-License-Identifier: MIT
"""Keep the CMD17 protocol and four CRCs. Inline only the byte-aligned payload clocks."""
from link_nes_card1255 import driver as prior,run,receiver,window,UNITS,Path,sys

def driver(source,dest):
    prior(source,dest)
    s=dest.read_text()
    start=s.index("static inline void wiggle_fast_neg1(void)")
    end=s.index("\n}",start)+2
    body=s[start:end].replace("static inline void wiggle_fast_neg1",
                               "static inline __attribute__((always_inline)) void payload_clock1258")
    begin=s.index("      if(datshift==8) {",s.index("    if(state==CMD_DAT) { /* transfer rest of data */"))
    stop=s.index("      } else {",begin)
    aligned=s[begin:stop]
    assert aligned.count("wiggle_fast_neg1();")==2
    s=s[:end]+"\n\n"+body+s[end:begin]+aligned.replace("wiggle_fast_neg1();","payload_clock1258();")+s[stop:]
    dest.write_text(s)

if __name__=="__main__":
    run(Path(sys.argv[1]),sd_stage=driver,receiver_stage=receiver,window_stage=window,
        optimize=("-flto","-flto-partition=one","-Wl,-u,nes_diag_begin,-u,nes_diag_observe,-u,nes_diag_progress,-u,nes_cf86_check094,-u,nes_checkpoint112,-u,nes_menu_classify076","-Oz"),rebuild=UNITS+("nes_sink_spi165","nes_css108","nes_cf86_session094","nes_diag_platform","nes_diag_runtime","nes_cost471","nes_menu_return","nes_checkpoint112","nes_menu076","hwinfo","crc32"),
        receiver_flags=("-Oz","-flto"),runtime_flags=("-Oz","-flto"))
