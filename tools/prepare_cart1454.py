# SPDX-License-Identifier: MIT
"""Bounded HUD scroll repetition, a single read-only retry, and an optional long JBK trace."""
from shutil import copytree
from prepare_boards1311 import edit
from prepare_cart1453 import ARM as BASE, OUT as PRIOR, MODES, GAMES, rom

OUT=PRIOR.parent/'nes-window1454'
ARM=OUT/'candidate'
LONG=OUT/'long'


def prepare(mode,long=False):
    assert not long or mode=='debug'
    target=LONG if long else ARM
    link=target/mode/'link'
    copytree(BASE/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    edit(src/'nes_planner211.c',
         (''' /* Reassert both ends of a temporary split. A single exceptional
  * line can return to a very long pane. Keep every distinct setting,
  * including one-line runs. No inference of equal pixels from CHR tags.
  * Limit reinforcement to an ordinary, nearly continuous viewport. */
 bool returning1453=anchored1446 && !p->patch_count && !backdrop_used &&
     p->hofs[0]==p->hofs[223] && p->vofs[0]==p->vofs[223];''',
          ''' /* Reassert the scroll at the edges of a small number of panes.
  * A HUD can return to its original X while the packed rows place it
  * at a different Y. Keep the existing per-column exception mapping,
  * including a mid-row fine Y switch, and all one-line settings.
  * Both new and old cases have at most five runs, each split into
  * three single lines and chunks of at most 32 lines. */
 bool returning1453=!p->patch_count && !backdrop_used && !wave && !compact1158 &&
     p->hofs[0]==p->hofs[223];'''))
    window=src/'nes_sink_window184.c'
    window.write_bytes(window.read_bytes().replace(b'\r\n', b'\n'))
    edit(window,
         ('#include "nes_frame900.h"', '#include "nes_frame900.h"\n#include "nes_mmc479.h"'),
         (''' uint8_t c=nes_wire_crc807(rx+1,18);
 if(rx[1]!=0xf7||rx[19]!=c)return fail(s,4);''',
          ''' uint8_t c=nes_wire_crc807(rx+1,18);
 /* E0 samples the current public counters without advancing a head.
  * As for the extended MMC5 tile reader, sample one more time only
  * after an undecodable response. Do not replay queue mutations, a
  * negative receipt, a flagged fault, failed transport or STOP. */
 if((rx[1]!=0xf7 || rx[19]!=c) && (nes_board_id==0xc6 || nes_board_id==0xc8)
    && !(rx[2]&0xf0) && !((rx[2]&2) && rx[7]>1)){
  '''+('if(!movement_slot)ptrcache[1902]++;' if mode=='debug' else '')+'''
  if(!io(s,tx,rx,20))return false;
  c=nes_wire_crc807(rx+1,18);
 }
 if(rx[1]!=0xf7||rx[19]!=c)return fail(s,4);'''))
    if mode=='debug':
        for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/name,('1453','1454',n))
        edit(src/'nes_native_runtime165.c',
             ('4*(1902-1760)','4*(1904-1760)'),
             ('_Static_assert(4*1902<=','_Static_assert(4*1904<='),
             ('(nes_board_id==0xc7 ? (last1374>=5600u', '''(nes_board_id==0xc8 ? (s->frames>2 && now-prev>5040000u) :
       nes_board_id==0xc7 ? (last1374>=5600u'''))
        edit(src/'nes_menu_diagnostic.c',
             (r'e8reason=%u\n",',r'e8reason=%u win=%u flags=%02x ack=%02x io=%u/%u last=%02x%02x sink=%u plan=%u e0retry=%lu long=%u\n",'),
             ('nes_plan215.phase,nes_plan215.reason);','''nes_plan215.phase,nes_plan215.reason,
     native_runtime165.transport.error,native_runtime165.transport.status_flags,native_runtime165.transport.ack_status,
     native_runtime165.transport.sent,native_runtime165.transport.retired,
     native_runtime165.transport.last[0],native_runtime165.transport.last[1],native_runtime165.sink.error,
     native_runtime165.plan.error,(unsigned long)(movement_slot ? 0 : ptrcache[1902]),!native_runtime165.limit);'''))
        if long:
            edit(src/'nes_runtime_board165.inc',
                 ('NULL,6000,&work.resident,','NULL,nes_board_id==0xc8?0u:6000u,&work.resident,'))
            edit(src/'nes_native_runtime165.c',
                 ('if((uint32_t)(s->ticks(s->ctx)-s->started)>=s->limit)',
                  'if(s->limit && (uint32_t)(s->ticks(s->ctx)-s->started)>=s->limit)'),
                 ('||!limit||limit>=0x80000000u','||(!limit && nes_board_id!=0xc8)||limit>=0x80000000u'),
                 (' if(s->steps++==4194304u)', ''' static uint32_t watchdog_tick1454;
 uint32_t watch1454=s->ticks(s->ctx);
 if(watch1454!=watchdog_tick1454){watchdog_tick1454=watch1454;s->steps=0;}
 if(s->steps++==4194304u)'''))
    for path in src.glob('nes_*.c'):path.touch()


if __name__=='__main__':
    for mode in MODES:prepare(mode)
    prepare('debug',True)
