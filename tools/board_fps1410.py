# SPDX-License-Identifier: MIT
"""Use the split left-edge window and matching 65816 client on both CHR RAM paths."""
from play_fps1410 import BASE,OUT,sys
from prepare_boards1333 import program,edit
import shutil

def board(tree,trial):
    assert tree in ('m5j','b153')
    src=BASE/(tree+'01')/tree
    dst=OUT/trial/tree
    shutil.copytree(src,dst)
    edit(dst/'nes_native_raster181.sv',
         (' || (display_mask[4] && display_mask[2]!=display_mask[1])',''),
         ('display_mask[1]!=normal_mask[1]','display_mask[2:1]!=normal_mask[2:1]'),
         ('{2{line_mask[1]}}',"(line_mask[3] ? line_mask[2:1] : 2'b00)"),
         ('line_mask==0 &&',"(line_mask & 8'hf9)==0 &&"),
         ('display_mask!=0 &&',"(display_mask & 8'hf9)!=0 &&"))
    (dst/'sink-program.hex').write_bytes((program().hex('\n')+'\n').encode())

if __name__=='__main__':board(*sys.argv[1:])
