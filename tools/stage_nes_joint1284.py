# SPDX-License-Identifier: MIT
"""Size contiguous BG plans by the work already available to the mapper."""
from unittest.mock import patch
import sys
from receiver_nes_joint1284 import ROOT
import stage_nes_joint1283 as old
from stage_nes_joint1278 import once

def make(trial,mode):
    with patch.object(old,'ROOT',ROOT/trial):
        old.make('literal',mode)
    src=ROOT/trial/'literal/paced/merge/B03'/mode/'link/src'
    f=src/'nes_plan_service200.c'
    s=f.read_text()
    if trial in ('gather','full','split'):
        # When there is no waiting map payload, keep the compact pair
        # with the following BG records. A map flush or END still drains.
        s=once(s,'if(bg675(p) && (nes_board_id', 'if(bg675(p) && (p->sink->map_next || nes_board_id!=0x95) && (nes_board_id')
        if trial!='gather':
            s=once(s,'((p->count==8 && q->kind==0) ||',
                   '((p->count==8 && q->kind==0 && p->sink->map_next) ||')
    if trial in ('split','burst','short'):
        # Give the producer another window when a long BG batch would
        # be blocked by the last few rows of CHR data.
        cap=10 if trial=='short' else 12
        s=once(s,'if(p->count<15 || !p->obj_start)return true;', f'''if(p->count=={cap} && p->sent>=2 && p->bytes=={cap*7} && q->kind==0 && p->bank_history==2)return flush(p);
 if(p->count<15 || !p->obj_start)return true;''')
    if trial in ('row','pack','early'):
        # The first BG row callback still flushes after at most three
        # confirmed rows. Start a partial burst earlier at the producer cap.
        lim={'row':15,'pack':8,'early':4}[trial]
        s=once(s,'  if(!p->early)return nes_plan549_first(p);',f'''  if(!p->early && p->bank_history==2 && !p->sent && !p->sink->map_next && p->count<{lim})return true;
  if(!p->early)return nes_plan549_first(p);''')
        s=once(s,'((p->count==8 && q->kind==0) ||',
                  '((p->count==8 && q->kind==0 && p->sink->map_next) ||')
    assert s!=f.read_text()
    f.write_text(s)

if __name__=='__main__':make(*sys.argv[1:3])
