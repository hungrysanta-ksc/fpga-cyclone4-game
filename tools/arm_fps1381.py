# SPDX-License-Identifier: MIT
"""Separate short map words from CGRAM/OAM words under a fixed input cadence."""
from arm_fps1380 import OUT as OLD, RTL, REPO, NAME, edit, shutil, sys
OUT=OLD.parent/'nes-window1381'
BASE=OLD/'copy'

def prepare(root):
    # The predicate enables op4 for repeated words. Keep section 5,
    # zero-fill and NROM identical across all four combinations.
    policies={'map':'section!=2', 'meta':'section==2 || section==5',
              'word':'1', 'both':'section==5'}
    compact=root.name in ('join','wide')
    batch=root.name in ('batch','pair','group')
    fill=root.name in ('full','lead','spread')
    prefix=root.name in ('prefix','short','rows','front','stream','early','contiguous','left','burst','dual')
    policy=policies['both' if compact or batch or fill or prefix else root.name]
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1380',key+b'1381')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        f=s/'nes_native_sink165.c'
        if prefix:
            if root.name in ('front','stream') and mode=='debug':
                edit(s/'nes_checkpoint112.c',('#include <stdio.h>','#pragma GCC optimize ("Oz")\n#include <stdio.h>'),
                      ('char suffix[16]="";','char suffix[16];suffix[0]=0;'))
            if root.name in ('early','contiguous','left','burst','dual'):
                # g < groups <= 32 inside the non-wrapping offer gate.
                # dirty is the same left-page union used by the sink.
                eligible={'early':'(g==3 && (p->map_dirty&7)==7)',
                          'burst':'(g==3 && (p->map_dirty&7)==7)',
                          'left':'(g==3 && (dirty&7)==7)',
                          'contiguous':'((dirty&63)==63)',
                          'dual':'((dirty&63)==63)'}[root.name]
                edit(s/'nes_planner211.c',
                  ('if(right || ((resident->map_stale[resident->target]|p->map_dirty)&(UINT64_C(1)<<(g-3)))){',
                   '''uint32_t dirty=(uint32_t)(resident->map_stale[resident->target]|p->map_dirty);
   if(right || (dirty&(1u<<(g-3)))){'''),
                  ('if(g>=9 && !right &&',f'if((g>=9 || {eligible}) && !right &&'))
            elif root.name=='stream':
                edit(s/'nes_planner211.c',('if(g>=9 && !right &&',
                     'if((g>=9 || (g==3 && (p->map_dirty&7)==7) || (g==6 && (p->map_dirty&63)==63)) && !right &&'))
            elif root.name!='short':
                # Only the first three contiguous, finalized left rows.
                # The existing non-wrap gate and credit query still apply.
                edit(s/'nes_planner211.c',('if(g>=9 && !right &&',
                    'if((g>=9 || (g==3 && (p->map_dirty&7)==7)) && !right &&'))
            if root.name in ('rows','short','burst','dual'):
                edit(s/'nes_plan_service200.c',('p->count==12 && p->bytes==84 && p->obj_start==84',
                        'p->count==8 && p->bytes==56 && p->obj_start==56'))
        elif fill:
            plan=s/'nes_plan_service200.c'
            # First-fill mode includes CHR RAM captures. Permit up to 15
            # descriptors, still subject to the existing byte and END limits.
            cut={'full':'','lead':'if(p->bank_history==1 && !p->sent && p->count==8 && p->buffer[4]==0x82)return flush(p);',
                 'spread':'if(p->bank_history==1 && !p->sent && p->count==4 && p->buffer[4]==0x82)return flush(p);'}
            edit(plan,('if(p->bank_history==1 && p->count==12 && p->bytes==84 && p->obj_start==84)return flush(p);',cut[root.name]))
        elif batch:
            plan=s/'nes_plan_service200.c'
            # Keep the first warm batch, OBJ boundary, END and flush on
            # either wire size or record limit. Test the two early cuts.
            if root.name in ('batch','group'):
                edit(plan,('((p->count==8 && q->kind==0 && p->sink->map_next) ||','('))
            if root.name in ('pair','group'):
                edit(plan,('if(bg675(p) && (nes_board_id!=0x95 || !p->window ||',
                    'if(bg675(p) && (p->buffer[14]+256u*p->buffer[15])==(p->buffer[7]+256u*p->buffer[8])+1 && (nes_board_id!=0x95 || !p->window ||'))
        elif compact:
            # No use scanning every palette word for short repeat splits
            # when the receiver will see literals on both sides anyway.
            # Leave the outstanding OBJ credit schedule and NROM alone.
            size=192 if root.name=='join' else 240
            edit(f,('section==4?(count>192?192:count):span_piece(b+at,count)',
                    f'section==4?(count>192?192:count):section==3 && nes_board_id!=0xa7?(count>{size}?{size}:count):span_piece(b+at,count)'))
        elif root.name!='both':
            edit(f,('section==5 || nes_board_id==0xa7 || !data',policy+' || nes_board_id==0xa7 || !data'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
