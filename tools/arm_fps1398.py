# SPDX-License-Identifier: MIT
"""Bounded input and receipt polling for the shared ARM path."""
from prepare_fps1398 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if root.name=='unpair1397':
            # Experimental link only. Keep the original 1397 instrumentation.
            sink=s/'nes_native_sink165.c'
            edit(sink,('(s->plan->bank_history==2 || (s->plan->bank_history && (uint32_t)(mask>>32)))','s->plan->bank_history==2'))
            sink.touch()
            continue
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1397',key+b'1398')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        plan=s/'nes_plan_service200.c'
        sink=s/'nes_native_sink165.c'
        rt=s/'nes_native_runtime165.c'
        # Follow the longest hold in each of the two transition bins.
        # Slot 6/7 is written only by its immediate successor. Never
        # displace a new maximum from the ordinary peak table.
        if mode=='debug':
            edit(rt,('if(now-prev>peak[0]){', '''if(now-prev>peak[0] || (slot-1u<2u && (uint16_t)peak[1]+1u==s->frames &&
        (slot+=5,peak+=40,1))){'''))
        # Share the same full-byte comparison at both token checks.
        for src in (plan,s/'nes_sink_window184.c',s/'nes_h1_stm32.c',s/'nes_checkpoint_host.c'):
            src.write_bytes(b'extern int different1393(const void *,const void *,unsigned);\n'+src.read_bytes().replace(b'memcmp(',b'different1393('))
        # Retain bank-history 2 pairing and compare the other case
        # with the unpaired control. Every map head retains the E0 guard.
        if 'single' in root.name:
            edit(sink,('(s->plan->bank_history==2 || (s->plan->bank_history && (uint32_t)(mask>>32)))','s->plan->bank_history==2'))
        # Same complete 64-bit count already used by movement logging.
        edit(s/'nes_budget210.c',('uint64_t mask=v->map_dirty;while(mask){b[B210_MAP_DIRTY]++;mask&=mask-1;}',
                                'b[B210_MAP_DIRTY]+=__builtin_popcountll(v->map_dirty);'))
        if 'drain' in root.name:
            # A dense span has crossed the left page boundary.
            # Let the consumer inspect the beam between map heads.
            # Only checked retirement is authoritative, never idle time.
            edit(sink,('if(early==3){s->map_next=', '''if(!early && g==32 && s->plan && s->plan->window &&
      s->plan->sent==2 && !wait_map880(s->plan->window,1))return fail(s,5);
  if(early==3){s->map_next='''))
        if 'quick' in root.name:
            edit(plan,('if(p->bank_history && p->sent==1 && !p->ending)','if(p->bank_history && !p->ending)'))
        if 'short' in root.name:
            edit(plan,('if(p->bank_history==2 && !complete485(p))','if(p->bank_history && !complete485(p))'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
