# SPDX-License-Identifier: MIT
"""Build the candidate with interleaved SD data CRCs, same pin and CRC coverage."""
import sys
from pathlib import Path
from link_nes_reuse1252 import run,receiver,window,UNITS

def driver(source,dest):
    s=(source/"stm32f4xx/sdnative.c").read_text()
    start=s.index("  uint16_t crc0=0",s.index("int get_and_check_datacrc("))
    end=s.index("    return 1;",s.index('printf("CRC mismatch',start))
    # Each column of 16 nibbles is one XMODEM CRC. Four steps can be
    # folded together because the highest non-leading tap is x^12.
    s=s[:start]+"""  uint32_t expected_hi=0, expected_lo=0;
  for(unsigned i=0;i<16;i++){
    uint32_t nibble=SD_DAT_IN;
    wiggle_fast_neg1();
    expected_hi=(expected_hi<<4)|(expected_lo>>28);
    expected_lo=(expected_lo<<4)|nibble;
  }
  wiggle_fast_neg1();
  uint32_t hi=0,lo=0;
  for(unsigned i=0;i<512;i+=2){
    /* Four parallel x^16 + x^12 + x^5 + 1 CRCs, in SD wire order.
       Four data nibbles advance the packed state by 16 bits.
       The three feedback offsets are 48, 20 and 0 bits. */
    uint32_t f=(hi>>16)^((uint32_t)buf[i]<<8)^buf[i+1];
    hi=(hi<<16)^(lo>>16)^(f<<16)^(f>>12);
    lo=(lo<<16)^(f<<20)^f;
  }
  if(hi!=expected_hi || lo!=expected_lo){
    printf("SD CRC mismatch %08lx %08lx / %08lx %08lx\\n",
           (unsigned long)expected_hi,(unsigned long)expected_lo,(unsigned long)hi,(unsigned long)lo);
"""+s[end:]
    dest.write_text(s)

if __name__=="__main__":
    run(Path(sys.argv[1]),sd_stage=driver,receiver_stage=receiver,window_stage=window,
        optimize=("-flto","-flto-partition=one","-Wl,-u,nes_diag_begin,-u,nes_diag_observe,-u,nes_diag_progress,-u,nes_cf86_check094,-u,nes_checkpoint112,-u,nes_menu_classify076","-Oz"),rebuild=UNITS+("nes_sink_spi165","nes_css108","nes_cf86_session094","nes_diag_platform","nes_diag_runtime","nes_cost471","nes_menu_return","nes_checkpoint112","nes_menu076","hwinfo","crc32"),
        receiver_flags=("-Oz","-flto"),runtime_flags=("-Oz","-flto"))
