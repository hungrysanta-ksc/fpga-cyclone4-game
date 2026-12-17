# SPDX-License-Identifier: MIT
"""Keep a compact pair in the planner until credit is available. No extra E9 buffer."""
from unittest.mock import patch
import sys
import stage_nes_joint1279 as old
from stage_nes_joint1280 import ROOT as BASE
from stage_nes_joint1278 import once

ROOT=BASE.with_name('nes-window1281')

def make(trial,mode):
    assert trial in ('pair','pace','merge','slack','burst','rows','early','credit','window','headroom','leadquiet')
    d=ROOT/trial
    with patch.object(old,'ROOT',d):
        old.make('B03',mode)
    src=d/'B03'/mode/'link/src'
    f=src/'nes_plan_service200.c'
    s=once(f.read_text(),'  if(bg675(p))return flush(p);',"""  /* The compact BG pair is already encoded and owned by p. Do not
   * wait in the middle of row production. append() retains all size
   * checks and the normal flush/END paths still require E8 credit. */
  extern uint8_t nes_board_id;
  if(bg675(p) && nes_board_id!=0x95)return flush(p);""")
    if trial not in ('pair','headroom','leadquiet'):
        # E9 FIFO capacity and descriptor ownership are still checked by poll().
        # Defer only when the planner can use the time on actual map work.
        s=once(s,'if(bg675(p) && nes_board_id!=0x95)return flush(p);',"""if(bg675(p) && (nes_board_id!=0x95 || !p->window ||
     p->window->last[0]!=2 || p->window->last[1]!=2))return flush(p);""")
    if trial in ('headroom','leadquiet'):
        # Only batch while a warm frame is still in the first part of the
        # scan after retire. A slow input needs the original first E9.
        s=once(s,'static bool bg675(','''#include "nes_cost471.h"
static uint32_t retired1281;
static bool bg675(''')
        s=once(s,'   p->pressure<<=1;', '''   retired1281=nes_cost471_now();
   p->pressure<<=1;''')
        s=once(s,'  if(!p->early)return nes_plan549_first(p);','''  extern uint8_t nes_board_id;
  if(!p->early && p->bank_history==2 && nes_board_id==0x95 &&
     !p->sent && p->count<4 && nes_cost471_available &&
     (uint32_t)(nes_cost471_now()-retired1281)<84u*10000u)return true;
  if(!p->early)return nes_plan549_first(p);''')
        s=once(s,'if(bg675(p) && nes_board_id!=0x95)return flush(p);','if(bg675(p))return flush(p);')
    if trial in ('credit','window'):
        # Old room test stopped offering rows even after real receipts.
        s=once(s,' *ready=false;\n if((uint16_t)',""" *ready=false;
 extern uint8_t nes_board_id;
 if(nes_board_id==0x95 && bg675(p) && !p->bulk_pending &&
    (uint16_t)(p->window->sent-p->window->retired)>=3){
  bool room;
  if(!nes_window532_room(p->window,&room))return fail(p,5);
  if(!room)return true;
 }
 if((uint16_t)""")
        if trial=='window':
            sink=src/'nes_native_sink165.c'
            sink.write_text(once(sink.read_text(),'  if(fragments>112/4){',"""  /* Right page queued. Give the buffered pair its E9 opportunity
   * before opening the scroll transfer. A bulk receipt is still owed. */
  if(nes_board_id==0x95 && s->plan->sent==1 && s->plan->count==2 &&
     s->plan->bytes==14 && !s->plan->bulk_pending){
   if(!nes_plan549_first(s->plan))return fail(s,5);
   if(s->plan->bulk_pending)return true;
  }
  if(fragments>112/4){"""))
    if trial in ('rows','early'):
        s=once(s,' if(q->kind==0){\n  if(!p->early)return nes_plan549_first(p);',""" extern uint8_t nes_board_id;
 if(q->kind==0){
  /* The caller already has a three-row/end-of-BG flush callback.
   * Let it own the first compact BG run in a warm frame. */
  if(!p->early && p->bank_history==2 && nes_board_id==0x95 && !p->sent){
   if(p->count<4)return true;
  }
  if(!p->early)return nes_plan549_first(p);""")
    f.write_text(s)
    if trial=='pair':return
    f=src/'nes_native_runtime165.c'
    s=once(f.read_text(),' /* The caller checks output credit/final identity',""" /* No more ordinary output after SEAL. If the input is also empty,
  * keep servicing STOP instead of starting another pair of transfers.
  * A completed input needs the display receipt alone. Never delay the
  * first check or an advancing credit. DWT-less operation stays bounded. */
 if(reason==2 && !progress && r->state==NES_NATIVE165_IDLE && nes_board_id==0x95)
  return nes_cost474_pause(ctx,check,reason,false,84u*64u);
 /* The caller checks output credit/final identity""")
    if trial in ('slack','burst','rows','early','credit','window','leadquiet'):
        plan=src/'nes_plan_service200.c'
        # Retain at least three ordinary probes; pace only when neither
        # E9 credit nor a tile is available on the current checked probe.
        z=once(plan.read_text(),'static bool wait485(struct nes_plan200 *p){',"""static bool wait485(struct nes_plan200 *p,unsigned reason){""")
        z=z.replace('p->window->guard,0,false)','p->window->guard,reason,false)')
        assert z.count('!wait485(p)')==2
        z=z.replace('!wait485(p)','!wait485(p, !flags && i>=3 ? 7 : 0)')
        plan.write_text(z)
        s=once(s,' if(reason==6){',""" if(reason==7){
  if(nes_board_id==0x95)return nes_cost474_pause(ctx,check,0,false,84u*192u);
  reason=0;
 }
 if(reason==6){""")
        s=once(s,'if(reason==2 && !progress && r->state==NES_NATIVE165_IDLE && nes_board_id==0x95)',
                'if(reason==2 && !progress && (r->state==NES_NATIVE165_IDLE || r->state==NES_NATIVE165_COMPLETE) && nes_board_id==0x95)')
        if trial=='burst':
            # An OAM reuse packet can use the existing FIFO ordered barrier.
            # It has no outstanding data producer. Recheck SEAL identity on completion.
            win=src/'nes_sink_window184.c'
            w=once(win.read_text(),'if(s->last[0] && (p[0]==1 ?',"""extern uint8_t nes_board_id;
 if(s->last[0] && !(nes_board_id==0x95 && p[0]==3 && s->last[0]==9 && s->last[1]==4) && (p[0]==1 ?""")
            win.write_text(w)
    if trial in ('credit','window'):
        q=src/'nes_plan_service200.c'
        q.write_text(q.read_text().replace('!flags && i>=3 ? 7 : 0','!flags && i>=8 ? 7 : 0'))
    if trial=='early':
        f.write_text(s)
        f=src/'nes_plan_service200.c'
        s=once(f.read_text(), '  if(!p->early && p->bank_history==2 && nes_board_id==0x95 && !p->sent){',
               '  if(!p->early && p->bank_history==2 && nes_board_id==0x95 && !p->sent && p->window->last[1]==2){')
    if trial in ('merge','headroom'):
        s=once(s,' bool input_wait=reason<=1 && s->plan.finished && !progress;',""" bool input_wait=reason<=1 && s->plan.finished && !progress;
 /* During short, unretired ordinary packets use fresh credit first.
  * Once started, never interrupt an input block or its checked pop. */
 if(input_wait && nes_board_id==0x95 && r->state==NES_NATIVE165_IDLE &&
    s->transport.last[1]==5 && s->transport.last[0]==2)input_wait=false;""")
    f.write_text(s)

if __name__=='__main__':
    for mode in sys.argv[2:]:make(sys.argv[1],mode)
