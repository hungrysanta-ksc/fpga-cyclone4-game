# SPDX-License-Identifier: MIT
"""Keep a sub-tile scroll with a composed seam in one map coordinate system."""
from shutil import copytree
from prepare_boards1311 import edit
from boards1458 import ARM, OUT, MODES

ALIGNED=OUT/'aligned'


def align(src):
    edit(src/'nes_planner211.c',('bool folded1453=flat1378 && !wave && !fixed1444 && groups<32 &&',
        """/* A fractional upper pane cannot change its map origin when the
  * single composed scanline becomes all backdrop. Use the same
  * placement as its non-flat neighbour in both alternating banks.
  * Keep blank-row folding, validation and the two DMA masks intact. */
 bool folded1453=flat1378 && !((s->raster[0]>>30)&7u) && !wave && !fixed1444 && groups<32 &&"""))


if __name__=='__main__':
    for mode in MODES:
        dst=ALIGNED/mode/'link'
        copytree(ARM/mode/'link',dst)
        align(dst/'src')
