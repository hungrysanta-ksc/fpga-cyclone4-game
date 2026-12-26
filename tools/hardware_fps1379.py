# SPDX-License-Identifier: MIT
"""Compare windowed ACK stalls even if a retained blank splits a long display gap."""
from itertools import accumulate
import json,sys
from pathlib import Path
from statistics import mean
from hardware_fps1371 import ROOT,measure,compare,summarize
from hardware_fps1378 import collect
from decode_cart1155 import ack_cycles

def capture(folder,ed,suffixes=('',' (1)',' (2)')):
    d=summarize(folder,ed,suffixes)
    collect(folder,ed,d)
    for run in d['runs']:
        data=(folder/f"nes-frame-debug{ed}{run['suffix']}.bin").read_bytes()
        g=ack_cycles(data,run['session_frames'],ed)
        ts=list(accumulate(g))
        run['transitions']={}
        for center in (13.94,50.49):
            # Use a fixed time window, since a different generation can
            # become the maximum in another run. Times refer to ACK end.
            idx=[j for j,t in enumerate(ts) if abs(t/84e6-center)<=0.25 and 1<=j<len(g)-1]
            i=max(idx,key=g.__getitem__)
            run['transitions'][str(center)]=dict(peak_end_s=ts[i]/84e6,peak_ms=g[i]/84000,
                peak_plus_next_ms=(g[i]+g[i+1])/84000,
                longest_pair_ms=max(g[j]+g[j+1] for j in idx)/84000,
                over70=sum(g[j]>5880000 for j in idx),
                excess_ms=sum(max(0,g[j]-2800000) for j in idx)/84000)
    d['transitions']={key:{k:round(mean(r['transitions'][key][k] for r in d['runs']),4)
                           for k in v} for key,v in d['runs'][0]['transitions'].items()}
    return d

def analyze(folder):
    ref=json.loads((ROOT/'analysis/nes-fps1379.json').read_bytes())['hardware1378']
    assert measure(folder,1378)==ref
    result=compare(ref,measure(folder,1379),1379)
    for ed in (1378,1379):result[str(ed)]=capture(folder,ed)
    return result
if __name__=='__main__':
    result=analyze(Path(sys.argv[1]))
    print(result['delta'],result['1378']['transitions'],result['1379']['transitions'])
    (ROOT/'analysis/nes-hardware1379.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
