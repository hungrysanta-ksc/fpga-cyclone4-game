# SPDX-License-Identifier: MIT
"""Weight each density bin by its number of displayed frames."""
from measure_fps1487 import read,unpack_from,accumulate,stats,Path,sys,json
from arm_fps1488 import OUT

def summary(ver,idx):
    d=read(ver,idx)
    assert d['crc']=='1f590c8c'
    raw=(Path.home()/'Downloads'/('nes-frame-debug'+str(ver)+(f' ({idx})' if idx else '')+'.bin')).read_bytes()
    n=d['frames']
    hist,marks=stats(raw,n)
    gaps=[v*2048/84000 for v in unpack_from(f'<{n}H',raw,3008)]
    def part(lo,hi):
        h=list(map(sum,zip(*hist[lo:hi])))
        count=h[0]
        g=[v for j,v in zip(marks,gaps) if lo<=j<hi]
        assert count==len(g)
        if not g:return dict(frames=0)
        return dict(frames=count,share=round(count*100/n,2),over60=sum(t>60 for t in g),
            over60_pct=round(sum(t>60 for t in g)*100/count,2),gap=round(sum(g)/count,3),
            fragments=round(h[1]/count,3),writes=round(h[2]/count,3),
            phases_ms=[round(v*256/84000/count,3) for v in h[3:]])
    d['groups']={name:part(l,h) for name,l,h in [('all',0,16),('<12',0,6),('12-17',6,9),('18-19',9,10),('20+',10,16)]}
    print(idx+1,d['whole']['fps'],d['whole']['over60'],d['exit_video'])
    for k,v in d['groups'].items():print(k,*v.values())
    return d
if __name__=='__main__':
    ver=int(sys.argv[1]) if len(sys.argv)>1 else 1487
    (OUT/f'physical{ver}.json').write_text(json.dumps([summary(ver,i) for i in range(3)],indent=2))
