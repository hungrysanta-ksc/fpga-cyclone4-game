# SPDX-License-Identifier: MIT
"""Keep map rows below a one-line raw boundary at stable WRAM/VRAM offsets."""
from prepare_fps1377 import OUT as OLD, REPO, TREE, NAME,edit
import sys,shutil
BASE=OLD/'arm01'
OUT=OLD.parent/'nes-window1378'

def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1377',key+b'1378')
                assert d!=f.read_bytes()
                f.write_bytes(d)
            # Use the same 2016-sample timeline on NROM as the other boards.
            # DQ4's separate movement recording remains in its original area.
            f=s/'nes_native_runtime165.c'
            d=f.read_text().replace('nes_board_id!=0xa7 && s->frames<=2016','s->frames<=2016')
            d=d[:d.index('  if(nes_board_id==0xa7 && nes_budget210.bin==3)')]+d[d.index('  nes_budget210_display(last1374'):]
            # Keep the cycle and bin summaries. The two old nested
            # ten-ms samples are unused by the binary log reader.
            d=''.join(q for q in d.splitlines(True) if 'phase226' not in q)
            f.write_bytes(d.encode())
            # There are no cache observations in the resident-slot collector.
            # Its 5s bins advance once per frame using elapsed, not serial.
            f=s/'nes_budget210.c'
            d=f.read_text()
            d=d[:d.index(' if(++s->serial==0)')]+d[d.index(' s->frame_start=elapsed;'):]
            f.write_bytes(d.encode())
        edit(s/'nes_planner211.c',('if(raw_count!=s->patch_count)return fail(p,15);', '''if(raw_count!=s->patch_count)return fail(p,15);
 bool flat1378=raw_count==1 && !slots[0] && !backdrop_used;'''),
             (' p->groups=(uint8_t)groups;', ''' /* One raw line has its own HDMA/CHR storage. Reserve one physical
  * map row for its ordinary counterpart so the lower pane stays put.
  * The reserved row is cleared before any prefix can be offered.
  * No wrap, compact aliases or reserved backdrop row on this path. */
 unsigned gap1378=32;
 if(flat1378 && !compact1158 && groups<32){
  unsigned line=lines[0];
  gap1378=0;
  while(gap1378<groups && first[gap1378]<line)gap1378++;
  /* The captured pixels all equal palette entry zero. The original
   * patched() flag still removes that line from every OBJ mask. */
  for(unsigned x=0;x<32;x++)map_word185(p,2*(32*gap1378+x),0);
  p->vofs[line]=(gap1378*8-line-1)&1023;
  p->patch_count=0;
  for(unsigned y=line+1;y<224;y++)p->vofs[y]=(p->vofs[y]+8)&1023;
 }
 p->groups=(uint8_t)groups;'''),
             ('row1309=(g+origin)&31;', 'row1309=(g+origin+(g>=gap1378))&31;'),
             ('((reuse+origin)&31)', '((reuse+origin+(reuse>=gap1378))&31)'))
        # Above the 112-byte prefix a stable tail still costs a full
        # palette+OAM WRAM comparison. Let the normal DMA path handle
        # dense OAM instead, retaining all of its visibility checks.
        edit(s/'nes_native_sink165.c',('bool reuse=same&&s->displayed', 'bool reuse=same&&p->objects<=112/4&&s->displayed'))
        for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':prepare(OUT/sys.argv[1])
