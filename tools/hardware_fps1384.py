# SPDX-License-Identifier: MIT
from hardware_fps1380 import ROOT, Path, analyze, sys, json

from decode_cart1155 import decode, ack_cycles
from itertools import accumulate
from hashlib import sha256

def windows(folder,edition):
    results=[]
    for suffix in ('',' (1)',' (2)'):
        data=(folder/f'nes-frame-debug{edition}{suffix}.bin').read_bytes()
        assert int.from_bytes(data[4:8],'little')==edition
        run=decode(data,board=0xa0)
        g=ack_cycles(data,run['frames'],edition)
        assert not run['truncated'] and not run['failed']
        ts=list(accumulate(g))
        assert len(g)==run['frames'] and min(g)>0 and 59<ts[-1]/84e6<=60
        q={'partial_at_stop':run['partial'],'suffix':suffix,'sha256':sha256(data).hexdigest(),'frames':len(g)}
        for center in [46.29,47.86]:
            ids=[j for j,z in enumerate(ts) if abs(z/84e6-center)<=.1]
            i=max(ids,key=g.__getitem__)
            q[str(center)]=dict(frame=i+1,end=ts[i]/84e6,previous_ms=g[i-1]/84000,peak_ms=g[i]/84000,
                next_ms=g[i+1]/84000,prev_pair_ms=sum(g[i-1:i+1])/84000,
                max_pair_ms=max(g[j-1]+g[j] for j in ids)/84000,
                max_three_ms=max(sum(g[j-1:j+2]) for j in ids)/84000,
                probe=next((p for p in run['peaks'] if p['frame']==i+1),None))
        results.append(q)
    return results

if __name__=='__main__':
    report=analyze(Path(sys.argv[1]),1384)
    report['focus']=windows(Path(sys.argv[1]),1384)
    print(report['delta'])
    (ROOT/'analysis/nes-hardware1384.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
