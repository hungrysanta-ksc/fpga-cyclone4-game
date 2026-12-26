# SPDX-License-Identifier: MIT
from prepare_fps1391 import OUT as LAST,RTL,REPO,NAME,TREE,edit,sys,shutil
BASE=LAST/'arm05'
OUT=LAST.parent/'nes-window1392'

def board(src):
    # The first fully blank frame can be exported as backdrop; never
    # hold back the first rendered frame for a second consecutive one.
    # The snapshot still checks for a later re-enable after CHR changes.
    edit(src/'nes_live_joint.sv',
         ('// CHR admission at 7:257. Do not start in a sustained blanked upload.',
          '// Admit one blank transition at most per sustained write burst.'),
         (' wire uploading1377=stream1377 && !(|native_display_mask[4:3]);',''' wire burst1392=stream1377 && !(|native_display_mask[4:3]);
 reg prev_burst1392;
 always @(posedge clk)
   if(reset)prev_burst1392<=0;
   else if(tap_ce && scanline==7 && cycle==257)prev_burst1392<=burst1392;
 wire uploading1377=burst1392 && prev_burst1392;'''))

def prepare(root):
    for rel in (TREE,'shared/191','shared/sh2u'):
        shutil.copytree(RTL/rel,root/rel)
        board(root/rel)
if __name__=='__main__':prepare(OUT/sys.argv[1])
