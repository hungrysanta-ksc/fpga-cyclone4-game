# SPDX-License-Identifier: MIT
"""Keep an empty OBJ mask edge from consuming a composed row."""
import shutil
import sys
from prepare_boards1312 import edit
from test_boards1314 import OUT, BASE, PRIOR


def board(root):
    b=root/'m4v'
    shutil.copytree(BASE/'m4v',b)
    edit(b/'nes_native_frame201.sv',
         (' nes_native_planes165 fetch(',''' // Both sprite planes for this line were evaluated in the preceding
 // fetch interval. A single real fetch (even a broken pair) prevents
 // treating an OBJ-only mask change as invisible. Outside visible dots
 // keep the original current/next-row transition rules.
 reg sprite_seen;
 always @(posedge clk)begin
   if(reset || release_frame)sprite_seen<=1;
   else if(ppu_ce)begin
     if(dot==257)sprite_seen<=0;
     else if((obj_low || obj_high) && obj_valid)sprite_seen<=1;
   end
 end
 // The raster comparator also checks dot 257 against the start mask.
 // A new edge at 257 still belongs to the next fetch interval below.
 wire empty_obj=!sprite_seen && dot>=2 && dot<=257 && display_mask[3];
 nes_native_planes165 fetch(.empty_obj(empty_obj),'''),
         (' nes_native_raster181 raster(', ' nes_native_raster181 raster(.empty_obj(empty_obj),'))
    edit(b/'nes_native_planes165.sv',
         ('module nes_native_planes165(', 'module nes_native_planes165(input wire empty_obj,'),
         ('display_mask[4:3]!=previous_render;', '''(display_mask[3]!=previous_render[0] ||
      ((!empty_obj || dot==257) && display_mask[4]!=previous_render[1]));'''))
    edit(b/'nes_native_raster181.sv',
         ('module nes_native_raster181(', 'module nes_native_raster181(input wire empty_obj,'),
         ('display_mask!=line_mask', "((display_mask^line_mask) & (empty_obj ? 8'hef : 8'hff))!=0"))


def arm(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(PRIOR/'trial03'/mode/'link',link)
        src=link/'src'
        if mode=='debug':
            count=0
            for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1313')
                    data=data.replace(prefix+b'1313',prefix+b'1314')
                if orig!=data:
                    f.write_bytes(data)
            assert count==7
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    for step in sys.argv[2:] or ['board','arm']:
        {'board':board,'arm':arm}[step](OUT/sys.argv[1])
