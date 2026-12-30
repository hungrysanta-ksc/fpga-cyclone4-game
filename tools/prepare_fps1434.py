# SPDX-License-Identifier: MIT
"""Bound the CHR lease to a single group or two adjacent groups when proved."""
import shutil
import sys
from prepare_fps1433 import ARM as BASE, OUT as PRIOR, MODES, edit
from prepare_fps1431 import RTL as OLD, TREE, NAME

OUT=PRIOR.parent/'nes-window1434'
RTL=OUT/'pair02'
ARM=OUT/'prefix'


def board():
    target=RTL/TREE
    shutil.copytree(OLD/'fit/inputs',target)
    edit(target/'nes_chr_snapshot.sv',
         ('reg seen,mixed;', '''reg seen,mixed,pair1434;
 // The first 128B group anchors a run. Never slide its start, since
 // both banks must invalidate every touched group until retirement.
 wire second1434=(group_id!=63 && changed_group==group_id+6'd1);'''),
         ('mixed<=1;seen<=0;', 'mixed<=1;seen<=0;pair1434<=0;'),
         ('mixed<=0;seen<=0;', 'mixed<=0;seen<=0;pair1434<=0;'),
         ('''   if(seen && group_id!=changed_group)mixed<=1;
   group_id<=changed_group;seen<=1;'''.replace('\n','\r\n'),'''   if(!seen) group_id<=changed_group;
   else if(second1434) pair1434<=1;
   else if(group_id!=changed_group) mixed<=1;
   seen<=1;'''),
         ("narrow?{2'b0,group_id}", "narrow?{1'b0,pair1434,group_id}"))


def arm(trial):
    for mode in MODES:
        dst=OUT/trial/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        src=dst/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1433','1434',n))
        if trial!='legacy':
            edit(src/'nes_native165.c',('if(version>1 || (version && !(flags&1) && (flags&384)))return fail(s,2);',
                 '''/* 2235 even flags 128..252 describe two adjoining groups.
    * Older images still produce only single groups or page masks. */
   if(version>1 || (version && !(flags&1) && flags>=128 &&
      (flags>=254 || (nes_board_id!=0x84 && nes_board_id!=0xb5))))return fail(s,2);'''))
            edit(src/'nes_resident211.c',('((key>>3)&63u)==changed-256',
                 '(((key>>3)&63u)-(changed&63u))<=((changed>>6)&1u)'))
            # rebuild221 has already invalidated both banks. Require every
            # visible BG key to have survived before using the fast projection.
            edit(src/'nes_resident211.c',
                 ('s->counts[3] || s->dirty_chr || s->counts[5]', 's->counts[3] || s->counts[5]'),
                 ('{slot=0;holes=true;}', '{if(s->dirty_chr)return false;slot=0;holes=true;}'))
        if trial in ('burst','prefix'):
            # Keep the same three-row packet boundary and a credit for tiles.
            edit(src/'nes_plan_service200.c',
                 ('p->sink->map_next<12 && long_page1283(p)', '''((p->sink->map_next<12 && long_page1283(p)) ||
     (!p->count && p->sink->map_next<18 && p->sink->map_next>=9))'''))
            edit(src/'nes_planner211.c',
                 ('origin+groups>32 && (g==3 || g==6)', '''origin+groups>32 && (g==3 || g==6 ||
      (direct1275 && regular1433 && (g==9 || g==12 || g==15 || g==18)))'''))
            edit(src/'nes_native_sink165.c',
                 ('!plan->window || (uint16_t)(plan->window->sent-plan->window->retired)>=2)return true;',
                  '!plan->window)return true;'),
                 (' /* Only these three finalized rows,', ''' /* At a page seam, extend only a contiguous, fully finalized
  * prefix. No credit spin or request priority inversion. */
 if((uint16_t)(plan->window->sent-plan->window->retired)>=2){
  if(row<3 || plan->count || !(maps869.issued1433&(UINT64_C(1)<<(row-1))))return true;
  bool room;
  if(!nes_window532_room(plan->window,&room))return fail(s,5);
  if(!room)return true;
 }
 /* Only these three finalized rows,'''))
        if trial=='prefix':
            # The mandatory zero descriptor has no CHR reads. No other
            # unsubmitted descriptor can lend a slot to a longer prefix.
            edit(src/'nes_plan_service200.c',('(!p->count && p->sink->map_next<18',
                 '(p->count==1 && p->bytes==3 && p->buffer[4]==0x82 && p->sink->map_next<18'))
            edit(src/'nes_native_sink165.c',('row<3 || plan->count ||',
                 'row<3 || plan->count!=1 || plan->bytes!=3 || plan->buffer[4]!=0x82 ||'))
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    for name in sys.argv[1:]:
        if name=='board':
            board()
        elif name=='image':
            import image_cart1413 as pkg
            pkg.OUT=OUT
            pkg.TRIALS[TREE]=RTL.name
            pkg.image(TREE,RTL.name,arm=ARM)
        elif name in ('motion','legacy','burst','prefix'):
            arm(name)
        else:
            raise ValueError(name)
