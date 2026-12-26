# SPDX-License-Identifier: MIT
"""Bounded input and receipt polling for the shared ARM path."""
from prepare_fps1396 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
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
                    d=d.replace(key+b'1395',key+b'1396')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        plan=s/'nes_plan_service200.c'
        sink=s/'nes_native_sink165.c'
        rt=s/'nes_native_runtime165.c'
        # Retain total E0 bytes. Replace the inclusive emit stopwatch with
        # checked final display probes (SEAL at head, or its full receipt).
        edit(rt,('uint32_t mark=s->ticks(s->ctx);\n bool ok=nes_plan200_emit','bool ok=nes_plan200_emit'),
             ('nes_budget210.bins[nes_budget210.bin][B210_COMPLEX]+=s->ticks(s->ctx)-mark;', ''))
        edit(s/'nes_sink_window184.c',('#include "nes_frame900.h"','#include "nes_frame900.h"\n#include "nes_budget210.h"'),
             ('s->retired=r;memcpy(ack,rx+7,12);','if(s->last[0]==3 && used<=1)nes_budget210.bins[nes_budget210.bin][B210_COMPLEX]++;\n s->retired=r;memcpy(ack,rx+7,12);'))
        # Only alter non-progress waits. First polls, successful retirements,
        # STOP checks and the final identity barrier stay on the normal path.
        if root.name!='queue':
            edit(rt,('84u*80u','84u*160u'))
        if root.name!='final':
            edit(rt,('84u*4u : 0) : reason==0 ? 84u*24u','84u*32u : 0) : reason==0 ? 84u*48u'))
        if root.name not in ('dual','ahead'):
            # PLAN still records the inclusive duration. Drop the nested,
            # redundant stopwatch so that this also fits debug Flash.
            edit(rt,('uint32_t mark=s->ticks(s->ctx);\n bool ok=nes_native_video211_plan','bool ok=nes_native_video211_plan'),
                 ('nes_budget210.bins[nes_budget210.bin][B210_REUSE_PLAN]+=s->ticks(s->ctx)-mark;', ''))
        if root.name in ('ahead','batch'):
            edit(plan,('if(p->count<15 || !p->obj_start','if(p->count<(!p->sent && p->bank_history==1 ? 8 : 15) || !p->obj_start'))
        if root.name=='wide':
            edit(plan,('*ready=(uint16_t)(p->window->sent-p->window->retired)<3;', '*ready=(uint16_t)(p->window->sent-p->window->retired)<4;'))
        if root.name=='lead':
            edit(rt,('s->plan.early=s->plan.bank_history==1;', 's->plan.early=false;'))
        if root.name in ('follow','follow2','follow3','one','defer'):
            # After a real op7, a map can occupy the next credit. The
            # checks above poll() leave two credits, and bulk_until is
            # never more than three packets behind after this enqueue.
            edit(plan,('*ready=!(flags&4);','*ready=!(flags&4) || (p->bank_history==1 && p->bulk_pending);'))
        if root.name in ('follow2','follow3','short','one','defer'):
            edit(rt,('(s->plan.tile_service || (s->transport.last[1] & ~4u)==1) ? (s->transport.last[1]==1 ? 84u*32u : 0) : reason==0 ? 84u*48u : 84u*128u','reason==0 ? 84u*48u : reason==1 ? 84u*64u : 84u*128u'))
        if root.name in ('follow3','short'):
            edit(plan,('*ready=(uint16_t)(p->window->sent-p->window->retired)<3;', '*ready=(uint16_t)(p->window->sent-p->window->retired)<2;'))
        if root.name=='one':
            edit(plan,('*ready=(uint16_t)(p->window->sent-p->window->retired)<3;', '*ready=(uint16_t)(p->window->sent-p->window->retired)<1;'))
        if root.name=='defer':
            edit(plan,('p->bank_history==1 && p->bulk_pending','p->bank_history==1 && p->bulk_pending && p->sent==1'))
        if root.name in ('guard','long','burst','slot','step','stride','flow'):
            # E8 is not a credit wait. Only a non-progress queue poll
            # borrows a longer guard interval, without delaying a new head.
            edit(rt,('(s->plan.tile_service || (s->transport.last[1] & ~4u)==1) ? (s->transport.last[1]==1 ? 84u*32u : 0) : reason==0 ? 84u*48u : 84u*128u','reason==1 ? 84u*128u : reason==0 && (uint16_t)(s->transport.sent-s->transport.retired)==4 ? 84u*80u : 0'))
        if root.name in ('long','burst','slot'):
            # A second page is already dirty. Give the first tile request
            # priority before lending the next row to the map.
            edit(sink,('if(!ready){if(!s->map_next)', 'if(!ready || ((uint32_t)(mask>>32) && s->map_next && !s->plan->sent && s->plan->bank_history==1)){if(!s->map_next)'))
        if root.name=='burst':
            edit(plan,('*ready=!(flags&4);','*ready=!(flags&4) || (p->bank_history==1 && p->bulk_pending);'))
        if root.name=='slot':
            edit(plan,('if(p->count<15 || !p->obj_start','if(p->count<(!p->sent && p->bank_history==1 ? 8 : 15) || !p->obj_start'))
        if root.name in ('step','stride','flow'):
            # Bound only stalled drains and full-queue backpressure.
            # Keep the 1395 E8 pacing when the queue has room.
            period=192 if root.name=='step' else 240
            edit(rt,('reason==1 ? 84u*128u : reason==0 && (uint16_t)(s->transport.sent-s->transport.retired)==4 ? 84u*80u : 0',f'reason==1 ? 84u*{period}u : (uint16_t)(s->transport.sent-s->transport.retired)==4 ? 84u*112u : 0'))
        if root.name=='flow':
            edit(sink,('if(!ready){if(!s->map_next)', 'if(!ready || ((uint32_t)(mask>>32) && s->map_next && !s->plan->sent && s->plan->bank_history==1)){if(!s->map_next)'))
            edit(plan,('*ready=!(flags&4);','*ready=!(flags&4) || (p->bank_history==1 && p->bulk_pending && p->sent==1);'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
