# SPDX-License-Identifier: MIT
"""Keep visible BG rows in place across 30-row NES vertical wraps."""
import shutil

from prepare_fps1428 import ARM as BASE, OUT as PRIOR, PROBES, RTL, TREE, MODES, edit

OUT = PROBES/'nes-window1429'
ARM = OUT/'wrap'

PLACEMENT = """  origin=(s->raster[0]>>5)&31;
  /* NES coarse Y wraps at 30 rows. SNES maps wrap at 32. Move the
   * physical origin by one row across the edge, not three. This is
   * placement only: rebuild and compare every exposed cell as before.
   * Store Y+1 so cold, STOP and restore cannot fabricate an edge. */
  if(origin==29 && resident->prev1429==1)resident->bias1429+=2;
  if(origin==0 && resident->prev1429==30)resident->bias1429-=2;
  resident->prev1429=origin+1;
  origin=(origin+resident->bias1429)&31;"""

SAMPLES = """   /* Debug only. Keep the first long interval and two successors
    * together, even if another gap occurs inside the group. */
   unsigned slot=12;
   if(ptrcache[1861]<12 && (ptrcache[1862] ||
      (last1374-1600u<3800 && now-prev>3780000u))){
    slot=ptrcache[1861]++;
    ptrcache[1862]=ptrcache[1862]?ptrcache[1862]-1:2;
   }
"""


def build():
    for mode in MODES:
        dst = ARM/mode/'link'
        shutil.copytree(BASE/mode/'link', dst)
        src = dst/'src'
        if mode == 'debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_budget210.c',1),('nes_checkpoint112.c',2)]:
                edit(src/name,('1428','1429',n))
            runtime=src/'nes_native_runtime165.c'
            s=runtime.read_text()
            edit(runtime,(s[s.index('   /* Slots 0..6'):s.index('   uint32_t *peak=ptrcache+1760')],SAMPLES))
        edit(src/'nes_resident211.h',('index_next[1152];\r\n};','''index_next[1152];
 uint8_t prev1429,bias1429;
};
#if __SIZEOF_POINTER__ == 4
_Static_assert(sizeof(struct nes_resident211)==6032,"keep ARM resident layout");
#endif'''))
        edit(src/'nes_planner211.c',('  origin=(s->raster[0]>>5)&31;',PLACEMENT))
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__ == '__main__':
    build()
