# SPDX-License-Identifier: MIT
"""Delay the native horizontal offset decision across transparent BG pixels."""
import shutil
import sys
from prepare_boards1312 import edit
from test_boards1315 import BASE,OUT,PRIOR


def board(root):
    b=root/'m4v'
    shutil.copytree(BASE/'m4v',b)
    edit(b/'rtl/ppu.sv',
        ('output wire [3:0] row_pixel,','output wire [3:0] row_pixel, output wire clear_window,'),
        ('assign row_pixel = {playfield_pipe_4[row_x]', '''// Every legal offset must select BG colour zero. Attributes do not
// matter for a transparent pixel, even behind a low-priority sprite.
assign clear_window = !(|playfield_pipe_1[7:0]) && !(|playfield_pipe_2[7:0]);
assign row_pixel = {playfield_pipe_4[row_x]'''),
        ('always @(posedge clk) if (ce && cycle == 1) row_x <= fine_x_scroll;', '''wire clear_window;
reg row_open;
// Dots 1..256 are the inputs to the registered pixels at dots 2..257.
// Lock on the first nontransparent window, including the current dot.
always @(posedge clk) if (ce) begin
    if (cycle == 1 || row_open) begin
        row_x <= fine_x_scroll;
        row_open <= clear_window;
    end
end'''),
        ('.row_x(row_x), .row_pixel(row_pixel),','.row_x(row_x), .row_pixel(row_pixel), .clear_window(clear_window),'),
        ('''assign native_fine_x=(cycle > 1 && cycle <= 257 &&
    (cycle == 257 || unchanged_bg)) ? row_x : fine_x_scroll;''','''// Capture-only link to raster181. Visible dots carry the mismatch
// verdict. Dot 257 carries the final offset, not a new displayed pixel.
assign native_fine_x=cycle==257 ? row_x : {2'b0,!row_open && !unchanged_bg};'''))
    edit(b/'nes_native_raster181.sv',
         ('line_t<=scroll_t;line_fine<=fine_x;', 'line_t<=scroll_t;'),
         ('if(midline && (palette!=line_palette || (fine_x!=line_fine &&', '''if(midline && dot==257)line_fine<=fine_x;
   if(midline && (palette!=line_palette || (dot!=257 && fine_x[0] &&'''))


def leading_obj(root):
    b=root/'m4v'
    edit(b/'nes_native_frame201.sv',
         ('reg sprite_seen;','reg sprite_seen,sprite_left;'),
         ('if(reset || release_frame)sprite_seen<=1;',
          'if(reset || release_frame)begin sprite_seen<=1;sprite_left<=1;end'),
         ('''if(dot==257)sprite_seen<=0;
     else if((obj_low || obj_high) && obj_valid)sprite_seen<=1;''',
          '''if(dot==257)begin sprite_seen<=0;sprite_left<=0;end
     else if((obj_low || obj_high) && obj_valid)begin
       sprite_seen<=1;
       if(obj_x[7:5]==0)sprite_left<=1;
     end'''),
         ('wire empty_obj=!sprite_seen && dot>=2', '''// Before dot 32, a sprite starting at X >= 32 cannot have
 // contributed any pixels. Follow the enable until that point.
 wire empty_obj=(!sprite_seen || (!sprite_left && dot<32)) && dot>=2'''))
    edit(b/'nes_native_raster181.sv',
         ('if(midline && dot==257)line_fine<=fine_x;', '''if(midline && dot==257)line_fine<=fine_x;
   if(midline && empty_obj)line_mask[4]<=display_mask[4];'''))


def read_drive(root):
    # All bus owners assert OE only for an exclusive read or write.
    # When exactly one is enabled, its direction is therefore !/RD.
    edit(root/'m4v/fxpak_nes_screen137_top.sv',
         ('.bus_drive(consumer_dir&&!consumer_oe)', '.bus_drive(!SNES_READ_IN&&!consumer_oe)'))


def arm(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(PRIOR/'trial01'/mode/'link',link)
        src=link/'src'
        if mode=='debug':
            count=0
            for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1314')
                    data=data.replace(prefix+b'1314',prefix+b'1315')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in src.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    for step in sys.argv[2:] or ['board','leading_obj','read_drive','arm']:
        {'board':board,'arm':arm,'read_drive':read_drive,'leading_obj':leading_obj}[step](OUT/sys.argv[1])
