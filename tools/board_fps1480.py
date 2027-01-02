# SPDX-License-Identifier: MIT
from pathlib import Path
import sys
from shutil import copytree
from prepare_boards1311 import edit
from board_fps1478 import counters
from arm_fps1479 import OUT as BASE
OUT=BASE.parent/'nes-window1480'

def us(k):
    dst=OUT/'debug'/k
    copytree(BASE/k/('readyFit' if k=='mn4' else 'fit')/'inputs',dst)
    p=dst/'nes_screen_status151.sv'
    # Same passive DMA and STOP probes as V47. SPI73 retains readiness.
    edit(p,('flags,frames,8\'d3',"6'd0,16'd0,8'd3"),
        ("(stage==0 && error_code==0)?{1'b0,boot_order}:error_code","error_code"),
        ('active_sync[1],!write_n,!romsel_n,!read_n,6\'d0','active_sync[1],3\'d0,6\'d0'),
        ('reg addr_stable,',"""reg was_probe;
 always @(posedge clk)was_probe<=addr_sync==24'h006001;
 reg addr_stable,"""),
        (".show(wr_end && pa_prev==0)",".show(rd_sync[1] && !rd_previous && was_probe)"),
        ("!rd_previous && addr_sync[23:16]==8'h7f &&","!rd_previous &&"),
        ("pa_meta,pa_sync,pa_prev;","pa_meta,pa_sync;reg to_ppu;"),
        ("pa_prev<=pa_sync;","to_ppu<=pa_sync==8'h18 || pa_sync==8'h19 || pa_sync==8'h22 || pa_sync==8'h04;"),
        ("(pa_prev==8'h18 || pa_prev==8'h19 || pa_prev==8'h22 || pa_prev==8'h04)","to_ppu"))
    counters(dst,'observer')

def gx():
    from board_fps1475 import inherited
    dst=OUT/'active/cs1'
    copytree(inherited('cs1'),dst)
    # Reserved BEGIN D6/D7. Same 128+32 geometry as short MMC1,
    # same six-bit checkpoint port as Color Dreams.
    edit(dst/'nes_rom_spi.sv',
         ("cd_small && nr_config[4] ?", "cd_small && nr_config[4] && !nr_config[2] ?"),
         ("arg[7:1]!=7'h41", "arg[7:1]!=7'h6b && arg[7:1]!=7'h41"))
    edit(dst/'cart_nrom.sv',
         ('wire cd=flags[19] && !flags[18];',"""wire gx=flags[19] && flags[16];
wire cd=flags[19] && (!flags[18] || gx);"""),
         ('written=cd ?', "written=gx ? {2'd0,prg_din[1:0],prg_din[5:4]} : cd ?"),
         ('(cd ? prg_din[7:4] : written[3:0])','(cd ? written[5:2] : written[3:0])'),
         ("(cd ? 6'h3f", "(gx ? 6'h0f : cd ? 6'h3f"),
         ('wire serial=flags[19] && flags[18];','wire serial=flags[19] && flags[18] && !gx;'),
         ('!serial && prg_ain[15] && !flags[16]','!serial && prg_ain[15] && (gx || !flags[16])'))

def surf():
    from board_fps1475 import OUT as wave
    for mode,source in [('active',wave/'active/v47'),('debug',BASE.parent/'nes-window1478/observer/v47')]:
        dst=OUT/mode/'v47'
        copytree(source,dst)
        # Committed raw rows leave the saved map and bank untouched.
        # Never bridge an exception-bearing row or a new scene.
        edit(dst/'nes_native_compact181.sv',
             ('previous_valid<=!row_patched && !empty_row;last_fine<=row_fine;',
              '''if(!row_patched && !empty_row)begin
       previous_valid<=1;last_fine<=row_fine;
     end else previous_valid<=previous_valid && !special;'''),
             ('(shift==1 || (shift!=0 && scroll_pixel==0))','(shift==1 || scroll_pixel==0)'))

if __name__=='__main__':
    for key in sys.argv[1:]:us(key)
    gx()
    surf()
