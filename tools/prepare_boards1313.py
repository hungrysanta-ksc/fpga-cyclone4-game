# SPDX-License-Identifier: MIT
"""Evaluate late fine-scroll writes against the live PPU shifters."""
import sys
import shutil
from prepare_boards1312 import edit, OUT as PREV, PROBES

OUT=PROBES/'nes-window1313'
BASE=PREV/'trial01'


def board(root):
    b=root/'m4v'
    shutil.copytree(BASE/'m4v',b)
    edit(b/'rtl/ppu.sv',
        ('module BgPainter(','''module BgPainter(
    input wire [2:0] row_x,
    output wire [3:0] row_pixel,'''),
        ("assign i = {1'b0, fine_x_scroll};", """assign i = {1'b0, fine_x_scroll};
assign row_pixel = {playfield_pipe_4[row_x], playfield_pipe_3[row_x],
                    playfield_pipe_2[row_x], playfield_pipe_1[row_x]};"""),
        ('BgPainter bg_painter(','''// The native display carries one horizontal offset per line. Compare
// the very same shift registers at that offset and the live PPU offset.
// Compare transparency as well as colour so sprite priority is preserved.
reg [2:0] row_x;
wire [3:0] row_pixel;
always @(posedge clk) if (ce && cycle == 1) row_x <= fine_x_scroll;
BgPainter bg_painter(
    .row_x(row_x), .row_pixel(row_pixel),'''),
        ('assign native_fine_x=fine_x_scroll;', '''wire unchanged_bg = row_pixel == bg_pixel_noblank ||
    (row_pixel[1:0] == 0 && bg_pixel_noblank[1:0] == 0);
// Only the capture tap changes. A single unequal visible pixel still
// makes the raster collector retain the entire composited line.
assign native_fine_x=(cycle > 1 && cycle <= 257 &&
    (cycle == 257 || unchanged_bg)) ? row_x : fine_x_scroll;'''))


def timing(root):
    # Sample the ROM readback mismatch at C0, like raw_loaded. Only C1
    # consumes the registered verdict and only for that same command.
    edit(root/'m4v/nes_rom_spi.sv',
         ('reg raw_loaded,raw_run,raw_ready,raw_load_ready;', '''reg raw_loaded,raw_run,raw_ready,raw_load_ready;
 reg raw_mismatch;
 always @(posedge mem_clk) raw_mismatch<=cmd68 && arg!=checked_data;'''),
         ('!offset_matches_next || arg!=checked_data','!offset_matches_next'),
         ('raw_causes[4] || (raw_end_command', 'raw_causes[4] || raw_mismatch || (raw_end_command'))


def spi(root):
    edit(root/'m4v/nes_rom_spi.sv',
         ("if(byte_count>=1 && byte_count<=7)snapshot<=", """// MISO is gated to bytes 1..7. The command byte overwrites
    // every snapshot bit, so shifting during hidden bytes is harmless.
    snapshot<="""),
         ("if(!error_hard && !error_response && !error_overlap && response_valid471)checked_data",
          """if(response_valid471 && check_enable && check_busy &&
      response_low471 && response_high471 && !error_hard && !error_overlap)checked_data"""))


def counter(root):
    # Let the Cyclone carry chain implement the full count in one increment.
    # Keep clear, preloaded length, completion and STOP on their original edges.
    lines=["    loaded_bytes[0]<=loaded_bytes[0] ^ 1'b1;"]
    lines.extend(f"    loaded_bytes[{i}]<=loaded_bytes[{i}] ^ (&loaded_bytes[{i-1}:0]);"
                 for i in range(1,20))
    edit(root/'m4v/nes_rom_loader.sv',
         ('\n'.join(lines),"    loaded_bytes<=loaded_bytes+20'd1;"))


def solid(root):
    # Reuse the 32 existing serial palette reads. During a copy, or on
    # any palette change, no prior solid-colour proof may be used.
    edit(root/'m4v/nes_native_raster181.sv',
         (' wire [4:0] bank=changed?', ''' reg monochrome;
 always @(posedge clk)begin
   if(reset || release_packet || begin_packet)monochrome<=0;
   else if(copy_busy)begin
     if(copy_color!=held_palette[5:0])monochrome<=0;
   end else if(active && row_commit && !row_patched && changed)monochrome<=1;
 end
 wire [4:0] bank=changed?'''),
         ('palette!=line_palette || fine_x!=line_fine ||',
          'palette!=line_palette || (fine_x!=line_fine && (copy_busy || changed || !monochrome)) ||'))


def compact(root):
    # Keep each row's fine Y. The 33 tags/attributes, not a Y wrap,
    # determine whether another physical map record is required.
    edit(root/'m4v/nes_native_compact181.sv',
         ("different || !previous_valid || row_fine==0 || row_fine!=last_fine+3'd1","different || !previous_valid"),
         ("row_fine,last_fine;", "row_fine;"),
         ("last_fine<=0;", "",2),("last_fine<=row_fine;", ""))


def arm(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        src=link/'src'
        edit(src/'nes_planner211.c',
             ('nes_board_id>=0xaa && nes_board_id<=0xac && prior_fine<8',
              '((nes_board_id>=0xaa && nes_board_id<=0xac) || (unsigned)(nes_board_id-0x97)<=1) && prior_fine<8'),
             ('if(nes_board_id!=0xb7 || compact1158)', 'if((nes_board_id!=0xb7 && (unsigned)(nes_board_id-0x97)>1) || compact1158)'))
        if mode=='debug':
            count=0
            for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1312')
                    data=data.replace(prefix+b'1312',prefix+b'1313')
                if orig!=data:
                    f.write_bytes(data)
            assert count==7
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for action in sys.argv[2:] or ['board','timing','compact','spi','counter','solid','arm']:
        {'board':board,'timing':timing,'compact':compact,'spi':spi,'counter':counter,'solid':solid,'arm':arm}[action](root)
