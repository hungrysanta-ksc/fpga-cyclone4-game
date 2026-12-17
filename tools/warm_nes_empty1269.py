# SPDX-License-Identifier: MIT
"""Run both direct phases with the diagnostic ARM and unchanged cold schedule."""
from warm_nes_live1264 import warm,os,Path,sys,snapshot,cart,contents
import json

def report(lead,root):
    def events(d):
        return [list(map(int,l.split())) for l in (d/f"final/keys01/s1-p{lead}-c1/events").read_text().splitlines()]
    rows=events(root)
    old=events(root.parent/"nes-window1266/obj/debug")
    assert len(rows)==len(old)==69 and [r[0] for r in rows]==list(range(907,976))
    assert all(a[:3]==b[:3] and a[5]<a[7] and 225<=a[8]<=246 for a,b in zip(rows,old))
    assert all(round((b[5]-a[5])/357366)==1 for a,b in zip(rows,rows[1:]))
    return dict(intervals=68,max_line=max(r[8] for r in rows),first_ack=rows[0][7],
                last_ack=rows[-1][7],last_ack_delta=rows[-1][7]-old[-1][7],
                max_ack_delta=max(a[7]-b[7] for a,b in zip(rows,old)))

def run(root,mesen):
    costs=[json.loads((root/str(n)/"cost.json").read_text())["lag"] for n in (210000,630000)]
    lag=list(map(max,zip(*costs)))
    assert len(lag)==97
    (root/"first02").mkdir()
    (root/"first02/cost.json").write_text(json.dumps(dict(lag=lag)))
    os.environ.setdefault("NES_RESIDENCY_TIMEOUT","540")
    (root/"final").mkdir()
    clocked=warm.clocked
    warm.clocked=lambda script,**kwargs:snapshot(clocked(script,**kwargs))
    warm.run(root,mesen,profile_root=root,transform=lambda b:cart(contents(root/"fit04/inputs")))
    for lead in (6,24):print(lead,report(lead,root))
if __name__=="__main__":run(Path(sys.argv[1]),Path(sys.argv[2]))
