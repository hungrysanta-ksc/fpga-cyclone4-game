# SPDX-License-Identifier: MIT
"""Exhaust all ordered RAW row sets via the last row and the number of runs."""
from pathlib import Path
from collections import Counter
from math import comb
import json

def ceil127(n):return (n+126)//127
def report():
    root=Path(__file__).resolve().parents[2]/'probes/nes-window1458/receiver'
    for mode in ('debug','release'):
        c=(root.parent/'repeat'/mode/'link/src/nes_planner211.c').read_text()
        assert 'if(!raw && index && index==p->patch_count && offset<=65 &&' in c
        assert 'y==lines[index-1]+1u && n>y+1)n=y+1;' in c
        assert '}else n=lines[index]-y>127 ? y+127 : lines[index];' in c
    state=Counter({(y,1+ceil127(y)):1 for y in range(224)})
    rows=[]
    for count in range(1,8):
        assert sum(state.values())==comb(224,count)
        acc=Counter()
        nxt=Counter()
        for (last,runs),freq in state.items():
            left=223-last
            enabled=left>1 and runs*5<=65
            old=runs+ceil127(left)
            new=runs+enabled+ceil127(left-enabled)
            assert 1<=old<=new<=16 and new<=old+1
            acc['max_bytes']=max(acc['max_bytes'],1+5*new)
            acc['rows']+=freq
            if enabled:acc['repeat']+=freq
            elif left>1:acc['capacity_guard']+=freq
            else:acc['no_two_lines']+=freq
            if new>old:acc['table_storage_growth_15']+=freq
            if count==7:continue
            for y in range(last+1,224):
                gap=y-last-1
                nxt[y,runs+ceil127(gap)+(gap>0)]+=freq
        rows.append(dict(raw=count,**acc))
        state=nxt
    print(rows)
    (root/'mode-capacity.json').write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':report()
