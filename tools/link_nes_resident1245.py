# SPDX-License-Identifier: MIT
"""Price the checked restart in the full 1238 link. No physical SD image."""
from pathlib import Path
import sys
from stage_nes_rows1238 import stage, run, once


def window(source,target):
    extra=Path("src/nes/firmware/nes_restart1244.inc").read_text()
    extra=once(extra,"  uint8_t crc=0;\n  for(unsigned j=1;j<=18;j++)crc=crc8(crc,rx[j]);",
               "  uint8_t crc=nes_wire_crc807(rx+1,18);")
    extra+=Path("src/nes/firmware/nes_recover1245.inc").read_text()
    target.write_text((source/target.name).read_text()+"\n"+extra)
    return ["-Wl,-u,recover1245"]


if __name__=="__main__":
    units=("nes_native_video165","nes_native_sink165","nes_plan_service200","nes_planner211",
           "nes_resident211","nes_sink_trace168","nes_trace166","nes_budget210","nes_sink_io170",
           "nes_rom_spi","usbcore","usbuser","cdcuser","usbinterface","printf","ymodem","rle",
           "main","memory","fpga","msu1","sgb","smc","snes","savestate","cic")
    run(Path(sys.argv[1]),receiver_stage=stage,window_stage=window,
        optimize=("-flto","-Oz"),rebuild=units)
