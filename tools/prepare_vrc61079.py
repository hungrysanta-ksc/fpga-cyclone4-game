"""Reuse the checked backdrop path for VRC6 rows with both PPU layers off."""
from shutil import copytree
from prepare_nes_kirby1023 import edit
from probe_vrc61078 import OUT as PRIOR

OUT = PRIOR.parent / 'nes-vrc61079'


def board():
    dest = OUT / 'board'
    copytree(PRIOR / 'board', dest, dirs_exist_ok=True)
    # Each row retains its own fine Y. Identical tags AND attributes across
    # all 33 fetches can share a map even when fine Y wraps or repeats.
    edit(dest, 'nes_native_compact181.sv',
         ('input wire blank_no_fetch,', 'input wire checked_uniform_split,blank_no_fetch,'),
         ('assign row_needs_patch=row_bad ||', '''// A changed map in the middle of a tile may occupy an entire map group
 // for one visually uniform line. The existing pixel RAM can carry exactly
 // that composed line, including sprite priority and the final pixel.
 wire pixel_split=checked_uniform_split && previous_valid && different && row_fine!=0 && column==33;
 assign row_needs_patch=pixel_split || row_bad ||'''),
         ("different || !previous_valid || row_fine==0 || row_fine!=last_fine+3'd1", "different || !previous_valid"),
         ("row_fine,last_fine;", "row_fine;"),
         ("row_fine<=0;last_fine<=0;", "row_fine<=0;"),
         ("last_fine<=row_fine;", ""))
    edit(dest, 'nes_patch_capture181.sv',
         (' input wire need_patch,', ' input wire [5:0] backdrop, output reg non_backdrop,\n input wire need_patch,'),
         (' wire [8:0] x=', ''' always @(posedge clk)begin
  if(reset || release_frame || (ce_after && visible && dot==1))non_backdrop<=0;
  else if(pixel_valid && color!=backdrop)non_backdrop<=1;
 end
 wire [8:0] x='''))
    edit(dest, 'nes_native_raster181.sv',
         (' input wire row_commit,',' input wire non_backdrop, output wire blank_no_fetch,\n input wire row_commit,'),
         (' assign row_needs_patch=row_bad;', ''' // Left-edge flags have no effect when both layers are disabled.
 wire layers_off=(line_mask & 8'hf9)==0;
 assign row_needs_patch=row_bad || (layers_off && non_backdrop);
 assign blank_no_fetch=layers_off && !row_needs_patch;'''),
         ("row_bad<=((display_mask", "row_bad<=((display_mask & 8'hf9)!=0 && (display_mask"),
         ('if(row_bad)errors[3]<=1;', 'if(row_needs_patch)errors[3]<=1;'),
         ("bank,3'b0,line_mask[4],1'b1,{2{line_mask[1]}},1'b0,",
          "bank,(layers_off ? 8'd0 : {3'b0,line_mask[4],1'b1,{2{line_mask[1]}},1'b0}),"))
    edit(dest, 'nes_native_frame201.sv',
         (' nes_patch_capture181 pixels(', ''' wire non_backdrop,blank_no_fetch;
 wire [5:0] real_groups;
 // Empty visible fields retain the ABI's zero group; the compact reader
 // supplies its 33 zero words when no tile group was collected.
 assign group_count=(real_groups==0 ? 6'd1 : real_groups);
 nes_patch_capture181 pixels(
  .backdrop(palette[5:0]),.non_backdrop(non_backdrop),'''),
         (".blank_no_fetch(1'b0)", '.checked_uniform_split(!non_backdrop && patch_count<7),.blank_no_fetch(blank_no_fetch)'),
         ('.exception_count(exception_count),.group_count(group_count)', '.exception_count(exception_count),.group_count(real_groups)'),
         (' nes_native_raster181 raster(', ' nes_native_raster181 raster(\n  .non_backdrop(non_backdrop),.blank_no_fetch(blank_no_fetch),'))


def arm(mode):
    dest = OUT / mode / 'link'
    copytree(PRIOR / mode / 'link', dest, dirs_exist_ok=True)
    src = dest / 'src'
    edit(src, 'nes_planner211.c', ('!NES_PATTERN_RAM && nes_board_id!=0x8c',
                                  '!NES_PATTERN_RAM && (nes_board_id & 0xfe)!=0x8c'),
         ('nes_board_id==0x86 && !s->counts[3] && prior_fine==7 && fy==0',
          '((nes_board_id==0x86 && prior_fine==7 && fy==0) || (nes_board_id==0x8d && prior_fine<8)) && !s->counts[3]'))
    if mode == 'debug':
        for name in ('nes_checkpoint112.c', 'nes_menu_diagnostic.c'):
            edit(src, name, ('debug1078', 'debug1079'))
        edit(src, 'nes_checkpoint112.c', ('DEBUG1078','DEBUG1079'))
        edit(src, 'nes_budget210.c', ('edition=1078','edition=1079'))
    (src / 'nes_h1_stm32.c').touch()


if __name__ == '__main__':
    import sys
    for arg in sys.argv[1:]:
        if arg=='board':
            board()
        elif arg in ('debug','release'):
            arm(arg)
        else:
            raise SystemExit('expected board, debug or release')
