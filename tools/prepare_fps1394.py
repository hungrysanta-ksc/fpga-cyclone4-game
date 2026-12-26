# SPDX-License-Identifier: MIT
from prepare_fps1393 import OUT as LAST,RTL,REPO,TREE,NAME,edit,sys,shutil
BASE=LAST/'arm10'
OUT=LAST.parent/'nes-window1394'

def prepare(root):
    for rel in (TREE,'shared/191','shared/sh2u'):
        shutil.copytree(RTL/rel,root/rel)
        edit(root/rel/'nes_live_joint.sv',
            ('prev_burst1392<=burst1392;', '''// A busy reader or an unavailable collector must not consume
     // the one permitted screen-off capture. A sustained upload
     // blocks further starts only after an actual admission.
     prev_burst1392<=burst1392 && (prev_burst1392 || capture_begin611);'''))
if __name__=='__main__':prepare(OUT/sys.argv[1])
