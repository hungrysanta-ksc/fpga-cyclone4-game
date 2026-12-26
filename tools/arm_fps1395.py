# SPDX-License-Identifier: MIT
"""Bounded input and receipt polling for the shared ARM path."""
from prepare_fps1395 import OUT,REFERENCE,RTL,REPO,NAME,edit,sys,shutil
def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(REFERENCE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1394',key+b'1395')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        plan=s/'nes_plan_service200.c'
        sink=s/'nes_native_sink165.c'
        # Leave one credit for a tile, but never force a status refresh
        # on a full prefix before the first E9.
        if root.name!='on':
            edit(plan,('return nes_plan200_valid(p) && nes_window532_room(p->window,ready);',
              '{*ready=(uint16_t)(p->window->sent-p->window->retired)<3;return nes_plan200_valid(p);}'))
        if root.name in ('pair','both'):
            # Two early packets before the first tile request; the
            # final immutable walk retains every unsubmitted row.
            edit(plan,('*ready=(uint16_t)(p->window->sent-p->window->retired)<3;', '*ready=(uint16_t)(p->window->sent-p->window->retired)<2;'))
        if root.name in ('literal','both','one','check','bg14','bg13','first','pump','zero','early'):
            edit(sink,('if(different1393(b+112,b+116,396))','if((s->plan && s->plan->sent>2) || different1393(b+112,b+116,396))'))
        if root.name=='one':
            edit(plan,('*ready=(uint16_t)(p->window->sent-p->window->retired)<3;', '*ready=(uint16_t)(p->window->sent-p->window->retired)<1;'))
        if root.name=='check':
            edit(plan,('if(p->bank_history==2 && !complete485(p))','if(p->bank_history && !complete485(p))'))
        if root.name in ('bg14','bg13'):
            limit=int(root.name[2:])
            edit(plan,('if(p->count<15 || !p->obj_start',f'if(p->count<(p->bank_history==1 && q->kind==0 ? {limit} : 15) || !p->obj_start'))
        if root.name in ('first','pump','early'):
            # A completed E9 leaves the producer running while the next
            # record is prepared. Accept only checked descriptors, never
            # assume a bank is free just because the E9 write completed.
            policy='p->bank_history && p->sent==1' if root.name=='first' else 'p->bank_history'
            edit(plan,('p->bank_history==2 && p->sent==1 && !p->ending',policy+' && !p->ending'))
        if root.name in ('zero','early'):
            # Use the first complete BG row callback instead of waiting
            # for a full request on an already resident pattern-RAM bank.
            edit(s/'nes_native_runtime165.c',('s->plan.early=s->plan.bank_history==1;', 's->plan.early=false;'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
