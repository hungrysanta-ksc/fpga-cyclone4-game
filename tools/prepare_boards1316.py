# SPDX-License-Identifier: MIT
"""Retain the normal per-line scroll for late fine-X overflow only."""
import shutil
import sys
from prepare_boards1312 import edit
from test_boards1316 import BASE,OUT,PRIOR


def board(root):
    b=root/'m4v'
    shutil.copytree(BASE/'m4v',b)
    edit(b/'nes_native_frame201.sv',
         ('raster(.empty_obj(empty_obj),','raster(.raw_full(&patch_count),.empty_obj(empty_obj),'))
    edit(b/'nes_native_raster181.sv',
         ('input wire empty_obj,','input wire raw_full,empty_obj,'),
         ('if(midline && (palette!=line_palette || (dot!=257 && fine_x[0] &&', '''// No raw slot remains. Preserve the locked line offset for a
   // fine-X change in the rightmost quarter. Other faults, including
   // any earlier mismatch latched into row_bad, still need a raw row.
   if(midline && (palette!=line_palette || (dot!=257 && fine_x[0] && !(raw_full && dot>9'd192) &&'''))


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
                    count+=data.count(prefix+b'1315')
                    data=data.replace(prefix+b'1315',prefix+b'1316')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in src.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    for step in sys.argv[2:] or ['board','arm']:
        {'board':board,'arm':arm}[step](OUT/sys.argv[1])
