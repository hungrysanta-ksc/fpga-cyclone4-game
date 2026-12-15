# SPDX-License-Identifier: MIT
"""Link the actual RUN receiver and cold path. No injected ARM packet list."""
from pathlib import Path
import sys
from stage_nes_rows1238 import stage, run, once

FW=Path("src/nes/firmware")
restart=(FW/"nes_restart1244.inc").read_text()
definition=restart[restart.index("struct recovery1244 {"):restart.index("static uint16_t")]


def receiver(source,target):
    stage(source,target)
    path=target.with_name("nes_native_runtime165.c")
    text=path.read_text()
    extra=definition+"""
extern bool restart1244(struct recovery1244 *,nes_window184_transfer,bool (*)(void *),void *,unsigned);
extern bool packet1244(struct recovery1244 *,const uint8_t *,unsigned);
"""+(FW/"nes_resume1247.inc").read_text()
    text=once(text,"bool nes_runtime165_begin(",extra+"\nbool nes_runtime165_begin(")
    text=once(text,"if(!nes_window184_init(","recovering1246=false;\n if(!nes_window184_init(")
    text=once(text,"s,65536))return fail(s,NES_RUNTIME165_DISPLAY);","s,65536))return stop1246(s);")
    text=once(text,"static bool output1229(","static bool stop1246(struct nes_native_runtime165 *);\nstatic bool output1229(")
    text=once(text,"if(!nes_window184_drain(w,ack))return fail(s,NES_RUNTIME165_DISPLAY);",
                   "if(!nes_window184_drain(w,ack))return stop1246(s);")
    text=once(text,"uint32_t committed950=","if(recovering1246)return rebuild1246(s);\n  uint32_t committed950=")
    path.write_text('#pragma GCC optimize ("Oz")\n'+text)


def window(source,target):
    extra=once(restart,"  uint8_t crc=0;\n  for(unsigned j=1;j<=18;j++)crc=crc8(crc,rx[j]);",
               "  uint8_t crc=nes_wire_crc807(rx+1,18);")
    target.write_text((source/target.name).read_text()+"\n"+extra)
    # Link only the smaller qsort, keeping native memcpy, CRC and FatFs ABI.
    from nes_input_oracle1192 import compiler
    import subprocess
    cc=compiler()
    lib=cc.parents[1]/"lib/gcc/arm-none-eabi/13.3.1/thumb/v7e-m+fp/hard/libg_nano.a"
    q=target.with_name("libc_a-qsort.o")
    subprocess.run([cc.with_name("arm-none-eabi-ar.exe"),"x",lib,q.name],
                   cwd=target.parent,check=True)
    assert q.read_bytes().startswith(b"\x7fELF")
    return [str(q),"-Wl,-u,nes_runtime165_step,-u,nes_runtime165_begin,-u,nes_return_copy_menu,-u,f_open,-u,f_close,-u,f_read,-u,f_lseek,-u,nes_native165_bulk"]


if __name__=="__main__":
    units=("nes_native_video165","nes_native_sink165","nes_plan_service200","nes_planner211",
           "nes_resident211","nes_sink_trace168","nes_trace166","nes_budget210","nes_sink_io170",
           "nes_rom_spi","usbcore","usbuser","cdcuser","usbinterface","printf","ymodem","rle",
           "main","memory","fpga","msu1","sgb","smc","snes","savestate","cic","cfg","yaml","fileops","cheat","sort","cli","sysinfo","filetypes",
           "gbc_dump","gbc_save","gbc_memio","gbc_menu","gbc_state_slots","gbc_state_transfer",
           "ff","nes_menu_diagnostic","nes_rom_verify","nes_h1_session","nes_savefile","nes_checkpoint_host","nes_h1_stm32")
    run(Path(sys.argv[1]),receiver_stage=receiver,window_stage=window,
        optimize=("-flto","-flto-partition=one","-Oz"),rebuild=units,runtime_flags=("-Oz","-flto"))
