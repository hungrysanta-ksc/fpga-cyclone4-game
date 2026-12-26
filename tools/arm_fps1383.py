# SPDX-License-Identifier: MIT
"""Evaluate confirmed input loans and early close without changing tile grouping."""
from arm_fps1382 import OUT as LAST, RTL, REPO, NAME, edit, shutil, sys
OUT=LAST.parent/'nes-window1383'
BASE=LAST/'map15'

def prepare(root):
    opts=set(root.name.split('_'))
    assert opts<=set('loan close pair front early copy check tail interval drain next cut ack repeat long'.split())
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1382',key+b'1383')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        if 'loan' in opts:
            edit(s/'nes_native_runtime165.c',
                ('r->state==NES_NATIVE165_IDLE) &&\n    s->transport.last[1]>=3','r->state==NES_NATIVE165_IDLE || r->state==NES_NATIVE165_RECEIVING) &&\n    s->transport.last[1]>=3'))
        if 'pair' in opts:
            edit(s/'nes_native_runtime165.c',('s->prefetch_left<=23','(s->prefetch_left<=23 && (s->prefetch_left&1))'))
        if 'close' in opts:
            edit(s/'nes_plan_service200.c',
                ('if(p->ending && p->count==1 && p->buffer[4]==0x83 && p->quiet_map)return true;',''))
        if 'front' in opts:
            edit(s/'nes_native_sink165.c',('if(reuse && (s->strip_dma_seen || s->hold1287)){','if(reuse){'))
        if 'early' in opts:
            edit(s/'nes_planner211.c',('if((g>=9 || (g==3','if((g>=6 || (g==3'))
        if 'ack' in opts:
            edit(s/'nes_plan_service200.c',('if(p->bank_history==2 && !complete485(p))return false;',
                                          'if(p->bank_history && !complete485(p))return false;'))
        if 'long' in opts:
            # In short fills polling E8 can overlap the last tile with the map.
            # For sustained fills collect the actual receipt instead of re-reading the owned token.
            edit(s/'nes_plan_service200.c',('if(p->bank_history==2 && !complete485(p))return false;',
              'if((p->bank_history==2 || (p->bank_history && p->sent>=4)) && !complete485(p))return false;'))
        if 'repeat' in opts:
            edit(s/'nes_plan_service200.c',('if(phase==NES_PLAN215_FINISH&&!complete485(p))return false;',
                                           'if(!complete485(p))return false;'))
        if 'drain' in opts or 'next' in opts:
            limit=21 if 'drain' in opts else 22
            edit(s/'nes_native_runtime165.c',('s->prefetch_left<=23',f's->prefetch_left<={limit}'),
                 ('At the original 17-block cutoff',f'At the {40-limit}-block cutoff'))
        if 'cut' in opts:
            edit(s/'nes_native_sink165.c',('section==4?(count>192?192:count)','section==4?(count>240?240:count)'))
        if 'copy' in opts:
            # Ordered halfwords preserve overlapping back references, including distance one.
            edit(s/'nes_native165.c',('do {*out++=*in++;} while(--len);',
                '''if(len&1){*out++=*in++;--len;}
   while(len){*out++=*in++;*out++=*in++;len-=2;}'''))
        if 'check' in opts:
            edit(s/'nes_native_runtime165.c',('s->prefetch_left<=23','s->prefetch_left==28 || s->prefetch_left<=23'))
        if 'interval' in opts:
            edit(s/'nes_native_runtime165.c',('s->prefetch_left<=23','s->prefetch_left<=23 || !(s->prefetch_left&7)'))
        if 'tail' in opts:
            if mode=='debug':
                edit(s/'nes_checkpoint112.c',('#include <stdio.h>','#pragma GCC optimize ("Oz")\n#include <stdio.h>'),
                     ('char suffix[16]="";','char suffix[16];suffix[0]=0;'))
            edit(s/'nes_native_sink165.c',(''' if(memcmp(b+112,b+116,396))
  return span(s,4,0,b,544);
 return packet(s,2,4,0,b,112)&&packet_wire(s,8,4,112,b+112,4,400)&&packet(s,2,4,512,b+512,32);''',
            ''' unsigned start=112;
 if(memcmp(b+112,b+116,396)){
  if(memcmp(b+256,b+260,252))return span(s,4,0,b,544);
  start=256;
 }
 return span(s,4,0,b,start)&&packet_wire(s,8,4,start,b+start,4,512-start)&&packet(s,2,4,512,b+512,32);'''))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
