# SPDX-License-Identifier: MIT
"""Bounded input and receipt polling for the shared ARM path."""
from prepare_fps1399 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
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
                    d=d.replace(key+b'1398',key+b'1399')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        sink=s/'nes_native_sink165.c'
        plan=s/'nes_plan_service200.c'
        # RLE is only selected after a full byte comparison. Preserve
        # the original offsets, queue credit and independent receipts.
        # Reuse always needs both validated banks. Target indexing
        # remains mandatory for the command serial, not for the logical AND.
        if 'both' in root.name:
            edit(sink,('s->ack635[r->target]&&s->ack635[1-r->target]', 's->ack635[0]&&s->ack635[1]'))
        if 'fill' in root.name:
            edit(sink,('section==5 || nes_board_id==0xa7 || !data','section>=2 || !data'),
                      ('if((s->plan && s->plan->sent>2) || different1393(b+112','if(different1393(b+112'))
        if 'bank' in root.name:
            edit(plan,('if(p->bank_history==2 && p->sent==1 && p->count==1 && !p->bulk_valid)',
                       'if(p->bank_history && p->sent==1 && p->count==1 && !p->bulk_valid)'))
        if 'reserve' in root.name:
            edit(plan,('p->window->retired)<3;return nes_plan200_valid(p);',
                       'p->window->retired)<(p->bank_history==1?1:3);return nes_plan200_valid(p);'))
        if 'edge' in root.name:
            # Keep one complete 192-byte head in hand at the page edge.
            edit(sink,('!early && g==32 && s->plan', '!early && g==32-3 && s->plan'),
                      ('s->plan->sent==2 && !wait_map880(s->plan->window,1)',
                       's->plan->sent==2 && !wait_map880(s->plan->window,4)'))
        if 'idle' in root.name:
            # Allow a bounded beam check even when the first E0 lands
            # just before the DMA service loop. STOP is checked each time.
            edit(sink,('s->plan->sent==2 && !wait_map880(s->plan->window,4)',
                       's->plan->sent==2 && !wait_map880(s->plan->window,12)'))
        if 'prefix' in root.name:
            # Initial map service keeps the third credit for tiles once
            # the cursor has covered the first 512 bytes. Handle a
            # dense prefix normally. No credit is inferred from the cursor.
            edit(plan,('p->window->retired)<3;return nes_plan200_valid(p);',
                       'p->window->retired)<(p->sink->map_next>=8?2:3);return nes_plan200_valid(p);'))
        if 'two' in root.name:
            edit(plan,('p->window->retired)<3;return nes_plan200_valid(p);',
                       'p->window->retired)<(p->bank_history==1?2:3);return nes_plan200_valid(p);'))
        if 'quick' in root.name:
            # One checked bank return before asking the producer again.
            edit(plan,('if(p->bank_history==2 && !complete485(p))','if(p->bank_history && !complete485(p))'))
        if 'head' in root.name:
            # Publish the initial compact BG run on a warm mutable bank.
            edit(plan,('if(p->count<15 || !p->obj_start || q->kind==3)return true;',
              'if(p->count<(!p->sent && p->bank_history==1 && q->kind==0?9:15) || !p->obj_start || q->kind==3)return true;'))
        if 'hide' in root.name:
            edit(sink,('if((s->plan && s->plan->sent>2) || different1393(b+112','if(different1393(b+112'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
