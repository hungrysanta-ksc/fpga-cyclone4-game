# SPDX-License-Identifier: MIT
"""1447 ARM changes. Preserve all sound settings and 1446 slot formats."""
import shutil
from prepare_cart1446 import OUT as PRIOR,ARM as BASE,MODES,GAMES,rom
from prepare_boards1311 import edit
import prepare_lag1447

OUT=PRIOR.parent/'nes-window1447'
ARM=OUT/'trial'

RECHECK=""" /* E8 is a read-only snapshot. JBR may take one fresh sample if the
  * first one is undecodable. Never repeat E9/EA, an I/O failure, a
  * well-formed negative status, or any descriptor or count mismatch. */
 bool header=rx[1]==0xd7 && rx[2]==4;
 bool crc=nes_wire_crc807(rx+1,18)==rx[19];
 if(nes_board_id==0xc6 && phase==NES_PLAN215_FLUSH && (!header || !crc) &&
    !(header && (rx[3]&0x80))){
  if(!nes_plan200_valid(p))return false;
  if(!p->transfer(p->ctx,tx,rx,20))return fail(p,3);
  header=rx[1]==0xd7 && rx[2]==4;
  crc=nes_wire_crc807(rx+1,18)==rx[19];
 }
 if(!header)return status215(p,phase,NES_PLAN215_HEADER,rx);"""

BOUNDARY=""" /* JBR: a large warm BG run must not turn into a mixed batch
  * while the consumer still owns an earlier map. Wait only at the
  * first OBJ, keep the existing token/credit checks and do not
  * consume the next tile descriptor speculatively. */
 if(nes_board_id==0xc6 && q->kind==1 && p->bank_history==2 &&
    p->sent && p->count>=8 && p->obj_start==p->bytes && p->window){
  if(!complete485(p))return false;
  uint8_t ack[12];
  if(p->window->last[1]==2 && p->window->sent!=p->window->retired &&
     !nes_window184_drain(p->window,ack))return fail(p,5);
  if(!flush(p))return false;
 }
"""

def prepare():
    for mode in MODES:
        link=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',link,dirs_exist_ok=True)
        src=link/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1446','1447',n))
            marker='  memcpy(buf+392,&native_runtime165,sizeof native_runtime165);'
            edit(src/'nes_runtime_board165.inc',(marker,marker+"""
  /* Preserve the runtime ABI and the acknowledgement log at 3008. */
  _Static_assert(1568+sizeof native_runtime165<=2988 && sizeof nes_plan215.reply==20,"E8 snapshot");
  memcpy(buf+747,nes_plan215.reply,20);"""))
            edit(src/'nes_menu_diagnostic.c',
                 ('#include "nes_run136.h"','#include "nes_run136.h"\n#include "nes_plan215.h"'),
                 ('rx=%u video=%u\\n','rx=%u video=%u e8phase=%u e8reason=%u\\n'),
                 ('native_runtime165.receiver_error,native_runtime165.video_error);',
                  'native_runtime165.receiver_error,native_runtime165.video_error,nes_plan215.phase,nes_plan215.reason);'))
        else:
            edit(src/'nes_plan_service200.c',('#include "nes_plan215.h"','#include "nes_plan215.h"\nextern uint8_t nes_board_id;'))
        prepare_lag1447.arm(src)
        marker=' p->started=true;p->generation=q->generation;'
        edit(src/'nes_plan_service200.c',
             (' if(rx[1]!=0xd7||rx[2]!=4)return status215(p,phase,NES_PLAN215_HEADER,rx);',RECHECK),
             (' if(nes_wire_crc807(rx+1,18)!=rx[19])return status215(p,phase,NES_PLAN215_CRC,rx);',
              ' if(!crc)return status215(p,phase,NES_PLAN215_CRC,rx);'),
             (marker,marker+'\n'+BOUNDARY))
        for path in src.glob('nes_*.c'):path.touch()
if __name__=='__main__':prepare()
