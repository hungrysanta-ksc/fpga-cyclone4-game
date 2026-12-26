# SPDX-License-Identifier: MIT
"""Bounded input and receipt polling for the shared ARM path."""
from prepare_fps1397 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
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
                    d=d.replace(key+b'1395',key+b'1397')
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
        # Retain the enclosing planner timer, and keep 1395 polling.
        edit(rt,('uint32_t mark=s->ticks(s->ctx);\n bool ok=nes_native_video211_plan','bool ok=nes_native_video211_plan'),
                ('nes_budget210.bins[nes_budget210.bin][B210_REUSE_PLAN]+=s->ticks(s->ctx)-mark;', ''))
        if root.name.startswith('pair'):
            # Permit exactly one additional adjacent, fully finalized packet
            # on the immutable final pass. Retain the full credit check.
            edit(sink,('bool pairable=early!=1 && s->plan && s->plan->bank_history==2 &&',
                       'bool pairable=early!=1 && s->plan && (s->plan->bank_history==2 || (s->plan->bank_history && (uint32_t)(mask>>32))) &&'))
        if 'gap' in root.name:
            # For a dense run, let the consumer see the empty queue between
            # two map packets. A progress flag can only shorten this wait.
            rows=int(root.name.split('gap')[1])
            edit(sink,('if(early==3){s->map_next=',f"""if(!early && g=={rows} && s->plan &&
       s->plan->bank_history==1 && s->plan->sent>4 && !wait_map880(s->plan->window,1))return fail(s,5);
  if(early==3){{s->map_next="""))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
