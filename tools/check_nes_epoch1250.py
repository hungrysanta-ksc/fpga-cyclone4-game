# SPDX-License-Identifier: MIT
"""Replay exact host-side records with 165's field order and sealing rules."""
import sys,json,hashlib
from arm_nes_epoch1250 import W,run

def payload(records,gen):
    buf=bytearray()
    for record in records:
        kind=record>>93
        assert ((record>>77)&65535)==gen
        index=(record>>64)&8191
        width=(8,1,7,5,7,1,2,8)[kind]
        buf.extend(((kind<<13)|index).to_bytes(2,"big"))
        buf.extend(gen.to_bytes(2,"big"))
        buf.extend((record&((1<<(width*8))-1)).to_bytes(width,"big"))
        if len(buf)>244 or (kind==7 and 0<index<=4):
            assert len(buf)<=256
            yield bytes(buf)
            buf.clear()
    assert not buf

def check(folder,out,phase):
    out.mkdir()
    host=[[] for _ in range(4)]
    for line in (folder/f"game-{phase}.txt").read_text().splitlines():
        if line.startswith("INPUT "):
            _,g,record=line.split()
            host[int(g)].append(int(record,16))
    def build(g,gen):
        return payload(host[g-970],gen)
    result=[]
    for first in (970,972):
        a=out/str(first)
        assert host[first-970] and host[first-969]
        for g in (first,first+1):
            d=list(build(g,g-first+1))
            print(g,len(host[g-970]),len(d),d[0][:12].hex(),d[-1].hex())
        pages=run(a,first,build)
        control=W/"arm03"/str(first)
        before=bytes.fromhex((control/"page.hex").read_text())
        for off in (0,4096):
            image=pages[off:off+4096]
            diff=sum(x!=y for x,y in zip(image,before[off:off+4096],strict=True))
            assert diff==0
            result.append(dict(frame=first+off//4096,records=len(host[first-970+off//4096]),
                sha=hashlib.sha256(image).hexdigest(),diff=diff))
        for name in ("wire.txt","expected.txt","arrivals.tsv"):
            print(first,name,(a/name).read_bytes()==(control/name).read_bytes())
    (out/"check.json").write_text(json.dumps(result,indent=2))
    print(result)
if __name__=="__main__":check(W/sys.argv[1],W/sys.argv[2],sys.argv[3])
