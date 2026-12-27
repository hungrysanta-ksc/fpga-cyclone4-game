# SPDX-License-Identifier: MIT
"""Preserve the phase guard and primary OAM paths from the two fitted 1425 boards."""
from pathlib import Path
import shutil
from prepare_boards1311 import edit, PROBES

OUT = PROBES/'nes-window1426'
PRIOR = PROBES/'nes-window1425'
TRIALS = {'jh': ('sai/phase02', 'sai/visible'), 'm36': ('astro/overlay', 'astro/guard')}


def prepare(tree):
    old, trial = TRIALS[tree]
    dst = OUT/trial/tree
    shutil.copytree(PRIOR/old/tree, dst)
    if tree == 'm36':
        # Every CHR ROM BG fetch can lose arbitration, including the
        # upper 128 KiB. Keep the existing bounded pre-sample wait.
        edit(dst/'rtl/nes.v',
             ('(bg_pattern_read && !prg_mask[17] && !ppumem_addr[17])','bg_pattern_read'))
    else:
        # JH inherited a sink that rejects SEAL for independently clipped
        # OBJ ($1A). Reuse the deployed consumer on the identical 65816 bus.
        other = PRIOR/'astro/overlay/m36'
        for name in ('nes_sink_bus165.sv','nes_sink_spi165.sv','nes_sink_bridge165.sv'):
            assert (dst/name).read_bytes()==(other/name).read_bytes()
        shutil.copyfile(other/'sink-program.hex',dst/'sink-program.hex')
        # Keep OBJ and its left clip on rows with BG disabled. Resolve those
        # rows against the existing transparent map row even if PPU fetched
        # the entire background. Mid-line changes still need a raw row.
        edit(dst/'nes_native_raster181.sv',
             ('output wire row_needs_patch,','output wire row_needs_patch,blank_no_fetch,'),
             ('assign row_needs_patch=row_bad;', '''assign row_needs_patch=row_bad;
 assign blank_no_fetch=!row_bad && !line_mask[3] && line_mask[4];'''),
             ("(display_mask & 8'hef)!=8'h0e)", "(display_mask & 8'hef)!=8'h0e && (display_mask & 8'hf9)!=8'h10)"),
             ('display_mask[1]!=normal_mask[1]', '(display_mask[3] && normal_mask[3] && display_mask[1]!=normal_mask[1])'),
             ("line_mask[4],1'b1,{2{line_mask[1]}}", 'line_mask[4:2],line_mask[3] && line_mask[1]'))
        edit(dst/'nes_native_frame201.sv',
             ('.group_count(group_count),','.group_count(real_groups),'),
             (' nes_native_compact181 compact(',''' wire [5:0] real_groups;
 assign group_count=real_groups==0 ? 6'd1 : real_groups;
 nes_native_compact181 compact('''),
             ('.row_needs_patch(raster_patch),', '.row_needs_patch(raster_patch),.blank_no_fetch(only_obj1426),'),
             ("wire compact_patch,raster_patch,fetch_patch;", "wire compact_patch,raster_patch,fetch_patch,only_obj1426;"),
             (".blank_no_fetch(1'b0)", ".blank_no_fetch(only_obj1426)"))
        edit(dst/'nes_native_compact181.sv',('blank_no_fetch && column==0;', 'blank_no_fetch && (column==0 || column==33);'))
    return dst


if __name__=='__main__':
    for tree in TRIALS:
        print(prepare(tree))
