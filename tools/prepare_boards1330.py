# SPDX-License-Identifier: MIT
"""Interpret the common captured raster format independently of cartridge IDs."""
import shutil
import sys
from prepare_boards1329 import OUT as PRIOR, PROBES, TREE, NAME, REPO, edit

OUT=PROBES/'nes-window1330'
BASE=PRIOR/'arm02'
CORE=PRIOR/'trial01'


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        src=link/'src'
        planner=src/'nes_planner211.c'
        gate,=[line for line in planner.read_text().splitlines()
               if 'if((!NES_PATTERN_RAM &&' in line and 'nes_board_id!=0xae)' in line]
        assert gate.endswith('||(s->rows[y]>>3)>=s->counts[0]/33||epoch(s,y)>=palettes||s->raster[y]>>49)return fail(p,3);')
        edit(planner,(gate,'''   /* A verified backdrop uses map row 31 on every cartridge.
    * The optional OBJ layer requires left-edge clipping. */
   if((s->rows[y]>>3)>=s->counts[0]/33||epoch(s,y)>=palettes||s->raster[y]>>49)return fail(p,3);'''),
             ('(nes_board_id!=0x97 || (p->display_mask&4))','(p->display_mask&4)'),
             ('unsigned first_normal=0;while(first_normal<224&&(patched(s,first_normal)||backdrop1046(s,first_normal)))first_normal++;',
              '''unsigned first_normal=0, fallback=0x1e;
 while(first_normal<224&&(patched(s,first_normal)||backdrop1046(s,first_normal))){
  if(!patched(s,first_normal) && (s->raster[first_normal]&(UINT64_C(1)<<40)))fallback=0x1a;
  first_normal++;
 }'''),
             ('first_normal==224?0x1e:', 'first_normal==224?fallback:'))
        if mode=='debug':
            changed=0
            for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    changed+=data.count(prefix+b'1329')
                    data=data.replace(prefix+b'1329',prefix+b'1330')
                if data!=orig:f.write_bytes(data)
            assert changed==7
        for f in src.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    arm(OUT/sys.argv[1])
