# SPDX-License-Identifier: MIT
"""Use producer credit without immediately posting a ready tile to the SNES FIFO."""
import sys
from unittest.mock import patch
import stage_nes_joint1281 as parent
from stage_nes_joint1278 import once
from stage_nes_joint1280 import PREV

ROOT=parent.ROOT.with_name('nes-window1282')

BOUNDED=('paced','bounded','local','plain','receipt')
YIELDING=('flex','flow')+BOUNDED
EARLY_ONLY=('stream','overlap','prime')
TRIALS=('split','short')+EARLY_ONLY+YIELDING

def variant_for(trial):
    assert trial in TRIALS
    return 'merge' if trial in ('short','overlap','flow','paced','receipt') else 'credit'

def make(trial,mode):
    variant=variant_for(trial)
    # Stage directly in the candidate's private build tree.
    with patch.object(parent,'ROOT',ROOT/trial):
        parent.make(variant,mode)
    src=ROOT/trial/variant/'B03'/mode/'link/src'
    if trial in ('local','plain'):
        # Keep 1280's ordinary E0/E8 and input pacing, without 1281 wait reasons.
        for name in ('nes_native_runtime165.c','nes_plan_service200.c'):
            f=src/name
            raw=(PREV/'B03'/mode/'link/src'/name).read_text()
            if name=='nes_plan_service200.c':
                credit=f.read_text()
                start=' *ready=false;'
                end=' if((uint16_t)(p->window->sent-p->window->retired)>=3 ||'
                if trial=='local':raw=once(raw,start,credit[credit.index(start):credit.index(end)].rstrip())
                raw=once(raw,'  if(bg675(p))return flush(p);','''  extern uint8_t nes_board_id;
  if(bg675(p) && (nes_board_id!=0x95 || !p->window ||
     p->window->last[0]!=2 || p->window->last[1]!=2))return flush(p);''')
            f.write_text(raw)
    # split1282 states 0 normal, 1 request during tail, 2 pinned, 3 final retry.
    f=src/'nes_plan_service200.h'
    f.write_text(once(f.read_text(),'uint8_t pressure;', '''uint8_t pressure;
 /* 1 = permit one request to pass the map tail, 2 = descriptor pinned. */
 uint8_t split1282;'''))
    f=src/'nes_plan_service200.c'
    s=once(f.read_text(),' if(rx[6]){',''' /* An observed bank cannot be reused until its checked op7 is consumed.
  * Do not synthesize a token, a bulk receipt, or a new queue credit. */
 if(p->split1282==2){
  if(!rx[6] || memcmp(p->bulk,rx+6,12))
   return status215(p,phase,NES_PLAN215_DESCRIPTOR,rx);
  p->split1282=0;
 }
 if(rx[6]){''')
    s=once(s,'   const uint8_t *d=rx+6;', '''   const uint8_t *d=rx+6;
   if(p->split1282==1 && result==5 && !p->bulk_valid && !p->bulk_pending){
    if(((unsigned)d[7]*256+d[6])!=p->generation || !token485(d))
     return status215(p,phase,NES_PLAN215_DESCRIPTOR,rx);
    memcpy(p->bulk,d,12);
    p->split1282=2;
    *flags=result;
    return true;
   }''')
    s=once(s,' if(!p->finished||!p->started',' if(p->split1282||!p->finished||!p->started')
    if trial in YIELDING:
        # No progress at the penultimate pair. Leave both real map credits
        # available. The next flush re-frames exactly the still-owned records.
        s=once(s,'  if(flags&1){','''  if(p->split1282==1 && !flags)return true;
  if(flags&1){''')
    if trial in BOUNDED:
        # Bound speculation in front of the remaining pair, never after the map.
        s=once(s,'if(p->split1282==1 && !flags)return true;',
               'if(p->split1282==1 && !flags && i>=2)return true;')
        s=once(s,'if(p->split1282==1 && result==5', 'if((p->split1282&1) && result==5')
    if trial=='receipt':
        # Stop lending the producer SPI when the CPU has one head left.
        # Query again after the actual map receipt before giving back the bus.
        s=once(s,'  if(p->split1282==1 && !flags && i>=2)return true;', '''  if(p->split1282==1 && !flags){
   struct nes_sink_window184 *w=p->window;
   if(i || (uint16_t)(w->sent-w->retired)<=1)return true;
   uint8_t ack[12];
   if(!nes_window184_through(w,ack,(uint16_t)(w->sent-1)))return fail(p,5);
   continue;
  }''')
    f.write_text(s)
    f=src/'nes_native_sink165.c'
    dispatch="""  struct nes_plan200 *plan=s->plan;
  if(nes_board_id==0x95 && plan->sent==1 && plan->count==2 &&
     plan->bytes==14 && plan->buffer[4]==0x80 && plan->buffer[11]==0x80 &&
     !plan->bulk_valid && !plan->bulk_pending && plan->window &&
     plan->window->last[0]==2 && plan->window->last[1]==2){
   plan->split1282=1;
   if(!nes_plan549_first(plan))return fail(s,5);
   if(plan->split1282==1)plan->split1282=0;
   if(plan->bulk_pending)return true;
  }
"""
    s=f.read_text()
    if trial in EARLY_ONLY+YIELDING:
        # Launch while a contiguous suffix is still in the ARM. Keep all op7 out of this run.
        tail=3 if trial=='stream' else 6
        s=once(s,'  if(early==3){s->map_next=(uint8_t)g;continue;}',
               f'  if(early==3 && g=={56-tail} && (mask>>g)=={(1<<tail)-1}){{\n'+dispatch.replace('if(plan->bulk_pending)return true;', '')+
               '  }\n  if(early==3){s->map_next=(uint8_t)g;continue;}')
    if trial in BOUNDED:
        dispatch=dispatch.replace('split1282=1;', 'split1282=3;').replace('split1282==1)', 'split1282==3)')
    if trial not in EARLY_ONLY:
        s=once(s,'  if(fragments>112/4){',dispatch+'  if(fragments>112/4){')
    f.write_text(s)

if __name__=='__main__':
    for mode in sys.argv[2:]:make(sys.argv[1],mode)
