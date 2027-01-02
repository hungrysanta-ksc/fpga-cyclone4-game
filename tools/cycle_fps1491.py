# SPDX-License-Identifier: MIT
"""Repeat an identical elevator sequence to separate cold and resident traffic."""
from check_fps1491 import OUT,PRIOR,scenes,trace,json
from supply_fps1427 import demand

def main():
    f=scenes('lift')
    assert len(f)==8
    rows=[]
    for root,mode in [(PRIOR/'fixed','release'),(OUT/'map','release'),(OUT/'fixed','release'),(OUT/'fixed','debug')]:
        d,tx=trace(root,mode,f*3,152)
        assert not rows or rows[0]['pixels']==d['pixels']
        if mode=='debug':assert prev==tx
        prev=tx
        tiles=[demand(a)[0] for a in tx]
        bg=[t['bg_tiles'] for t in tiles]
        obj=[t['obj_tiles'] for t in tiles]
        def size(a):return int.from_bytes(a[13:15] if a[1]==2 else a[15:17],'little')
        maps=[[a for a in r if a[0]==225 and a[1] in (2,4,5) and a[2]==2] for r in tx]
        d.update(bg=bg,objs=obj,maps=[sum(map(size,r)) for r in maps],
             partial=sum(bool((int.from_bytes(a[11:13],'little')|size(a))&63) for r in maps for a in r),
             total_map=sum(size(a) for r in maps for a in r),bg_total=sum(bg),packets=sum(map(len,maps)))
        rows.append(d)
        print(root.name,mode,bg[:8],sum(bg[8:]),sum(obj),d['maps'][:8],d['partial'],d['total_map'],d['wire'],d['thumb'],flush=True)
    (OUT/'cycle.json').write_text(json.dumps(rows,indent=2))
if __name__=='__main__':main()
