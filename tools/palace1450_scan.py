# SPDX-License-Identifier: MIT
"""Talk window CHR alias and BG group counts from restored Mesen sessions."""
from collections import Counter
import json
from zlib import crc32
from palace1450 import ROOT,counts,events

def scan(route,start,stop):
    r=events(route)
    m=bytearray(r['chr'])
    r['chr']=m
    prior=None
    results=[]
    for f in range(3560,stop):
        if f>=start:
            key=(tuple(r[f,'N'][0]),tuple((int(b),int(v)) for y,d,b,v in r[f-1,'B']),crc32(m))
            if key!=prior:
                prior=key
                orig=counts(r,f)
                line=None
                after=[]
                for s,row in orig:
                    shared=[]
                    for tag,at in row:
                        if tag!=-1:
                            p=m[16*tag:16*tag+16]
                            if p[0] and p==bytes([p[0]])*8+bytes(8):
                                if line is None:line=(p,tag)
                                if line[0]==p:tag=line[1]
                        shared.append((tag,at))
                    if not after or after[-1]!=shared:after.append(shared)
            results.append((f,len(orig),len(after),len(r[f,'W']),line[0][0] if line else 0))
        for y,k,v in r[f,'W']: m[int(k)]=int(v)
    print(route,start,stop,'counter',Counter((n,p)for f,n,p,w,l in results),'lines',Counter(l for f,n,p,w,l in results))
    print('bad frames',[(f,n,p,w,l)for f,n,p,w,l in results if n>32 and not w][:8])
    (ROOT/(route+'.json')).write_text(json.dumps(results))
    return results

if __name__=='__main__':
    for p in [('right',3630,4290),('south',3850,4740),('zhang',5100,5580),('guard',3630,4060)]:scan(*p)
