# SPDX-License-Identifier: MIT
"""Split an early descriptor observation from ownership of a queue slot."""
import sys
from unittest.mock import patch
import stage_nes_joint1290 as prev
from stage_nes_joint1278 import once

ROOT=prev.ROOT.with_name("nes-window1293")

def make(name,mode):
    first,last={'observe':(13,16),'pair':(16,17),'fast':(16,17),'lead':(16,17),'credit':(16,17),'tail':(16,17),'ready':(16,17),'suffix':(16,17)}[name]
    with patch.object(prev,'ROOT',ROOT):
        prev.make("runs",mode,dest1292=name)
    src=ROOT/name/"front/row/literal/paced/merge/B03"/mode/"link/src"
    f=src/"nes_planner211.c"
    s=once(f.read_text(),'''   extern bool service1288(void *);
   if((g==defer1287+3 || g==defer1287+13) && !service1288(resident->ctx))return fail(p,7);''',
    f'''   extern bool service1293(void *,bool);
   unsigned progress=g-defer1287;
   if((progress==3 || progress=={first} || progress=={last}) &&
      !service1293(resident->ctx,progress=={last}))return fail(p,7);''')
    if name in ('lead','credit','tail','ready','suffix'):
        # Sample first. When ready, keep the bank pinned across one row.
        # The next service must revalidate it before spending a queue slot.
        s=once(s,'resident->ctx,progress==17','resident->ctx,progress==16')
    if name!='observe':
        s=once(s,'progress==3 || progress==','progress==')
    f.write_text(s)
    f=src/"nes_native_runtime165.c"
    s=once(f.read_text(),'''bool service1288(void *ctx){''','''bool service1293(void *ctx,bool sample){''')
    s=once(s,''' return !s->plan.sent || nes_plan527_map_credit(&s->plan,&idle);''',
    ''' struct nes_plan200 *p=&s->plan;
 if(!p->sent)return true;
 if(!sample)return nes_plan527_map_credit(p,&idle);
 if(p->bulk_valid || p->split1282)return true;
 /* One sample may pin the first unconsumed head. No slot is spent here. */
 p->split1282=5;
 if(!nes_plan527_map_credit(p,&idle))return false;
 if(p->split1282==5)p->split1282=0;
 return true;''')
    if name=='ready':
        # When the sample pins a live head, validate it before another
        # row. An empty sample still leaves that row available for work.
        s=once(s,'if(!sample)return nes_plan527_map_credit(p,&idle);',
               'if(!sample)return p->bulk_valid || nes_plan527_map_credit(p,&idle);')
        s=once(s,'if(p->split1282==5)p->split1282=0;',
               'if(p->split1282==2)return nes_plan527_map_credit(p,&idle);\n if(p->split1282==5)p->split1282=0;')
    if name in ('credit','tail','ready','suffix'):
        # Yield sooner for both producer room and final data. Never assume
        # bulk retirement from an empty queue status or a ROM grant.
        s=once(s,' : 84u*128u);',' : reason==0 ? 84u*64u : 84u*128u);')
    if name in ('fast','lead'):
        # Keep the bounded input opportunity. Recheck an empty producer
        # at half the long idle interval while draining the final plan.
        s=once(s,' : 84u*128u);',' : reason==0 && s->plan.ending ? 84u*64u : 84u*128u);')
    f.write_text(s)
    f=src/"nes_plan_service200.c"
    # A pinned response still takes the full second E8 CRC and all 12 bytes
    # must match before the next ordinary submission may own the bank.
    s=once(f.read_text(),'if((p->split1282&1) && result==5 &&','if((p->split1282==5 || ((p->split1282&1) && result==5)) &&')
    if name in ('tail','ready','suffix'):
        # An E9 credit does not spend an E1 slot or release a tile bank.
        # Only the final flush may run ahead of the last pending receipt.
        # New heads, FINISH and SEAL still have to retire it through E0.
        s=once(s,'if(p->bank_history==2 && !complete485(p))',
               'if(p->bank_history==2 && !(phase==NES_PLAN215_FLUSH && p->ending && p->sent>1) && !complete485(p))')
    if name=='suffix':
        # With a deferred map suffix, the first group already has a
        # scheduled E8 service. Let E9 run before polling for its head.
        s=once(s,'if(p->bank_history==2 && p->sent==1 && !p->ending)',
               'if(p->bank_history==2 && p->sent==1 && !p->ending && !p->sink->hold1287)')
    f.write_text(s)

if __name__=='__main__':make(*sys.argv[1:3])
