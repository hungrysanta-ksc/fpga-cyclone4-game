# SPDX-License-Identifier: MIT
"""Build from 1380, with independent prefix and compact BG batch policies."""
from arm_fps1381 import BASE, OUT as LAST, RTL, REPO, NAME, edit, shutil, sys
OUT=LAST.parent/'nes-window1382'

def prepare(root):
    assert root.name in ('map12','map15','first12','union15','ack12','ack15','ackfirst','map13','map14','queued')
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1380',key+b'1382')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        # Nonwrapping left page only. Offer a complete three-row prefix
        # to the existing credit and tile priority checks.
        mask='dirty' if root.name=='union15' else 'p->map_dirty'
        edit(s/'nes_planner211.c',
          ('if(right || ((resident->map_stale[resident->target]|p->map_dirty)&(UINT64_C(1)<<(g-3)))){',
           '''uint32_t dirty=(uint32_t)(resident->map_stale[resident->target]|p->map_dirty);
   if(right || (dirty&(1u<<(g-3)))){'''),
          ('if(g>=9 && !right &&',f'if((g>=9 || (g==3 && ({mask}&7)==7)) && !right &&'))
        # The normal 15-record/240-byte and END checks remain in append().
        cut='if(p->bank_history==1 && p->count==12 && p->bytes==84 && p->obj_start==84)return flush(p);'
        after={'map12':cut,'map15':'','union15':'',
               'map13':cut.replace('==12','==13').replace('==84','==91'),
               'map14':cut.replace('==12','==14').replace('==84','==98'),
               'queued':cut.replace('p->count==12','p->sink->map_next && p->count==12'),
               'ack12':cut,'ack15':'',
               'first12':cut.replace('p->count==12','p->sent<=1 && p->count==12'),
               'ackfirst':cut.replace('p->count==12','p->sent<=1 && p->count==12')}[root.name]
        if after!=cut:edit(s/'nes_plan_service200.c',(cut,after))
        if root.name.startswith('ack'):
            # Until op7 retires E8 may return the same owned token.
            # Use the same checked E0 receipt as the warm ROM path.
            edit(s/'nes_plan_service200.c',
                 ('if(p->bank_history==2 && !complete485(p))return false;',
                  'if(p->bank_history && !complete485(p))return false;'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
