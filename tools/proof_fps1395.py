# SPDX-License-Identifier: MIT
"""Compare the transmitted E1 payloads after expanding OAM repeat packets."""
from replay_fps1395 import flow,prev,Timed,scene,patch,BASE,OUT,sys,json,ProcessPoolExecutor
from hashlib import sha256

def replay(fw,folder,mode,seq,ready,slots,d):
    with patch.object(flow,'ClockPeer',prev.Probe),patch.object(flow,'Track',Timed):
        _,_,t=flow.run(fw,mode,seq,16000,ready,slots,d)
    packets=sorted(bytes(x[:3]+x[4:-2]) for x in t.trace if x[0]==225)
    r=json.loads((folder/'row.json').read_bytes())
    assert sha256(b''.join(sha256(x).digest() for x in packets)).hexdigest()==r['payloads']
    oam={}
    fixed=[]
    for tx in t.trace:
        if tx[0]!=225:continue
        p=tx[1:-2]
        if p[1]!=4 or p[0] not in (2,8):
            fixed.append(bytes(p[:2]+p[3:]))
            continue
        word=lambda i:int.from_bytes(p[i:i+2],'little')
        data=p[16:]
        assert word(12)==len(data)
        if p[0]==8:
            assert len(data)==4 and word(14)%4==0
            data*=word(14)//4
        for i,x in enumerate(data,word(10)):
            k=word(8),i
            assert k not in oam and i<544
            oam[k]=x
    return sorted(fixed), sorted(oam.items())

def test(job):
    n,key=job
    end,ready,mode=key.rsplit('-',2)
    seq,slots,d=scene(int(end))
    a,b=[replay(root,OUT/'timing'/name/key,mode,seq,int(ready),slots,d) for name,root in [('base',BASE),(n,OUT/n)]]
    assert a==b,(key,len(a[1]),len(b[1]),[x[:16] for x in a[0] if x not in b[0]])
    return key,sha256(repr(a).encode()).hexdigest()

if __name__=='__main__':
    n=sys.argv[1]
    keys=[f.parent.name for f in (OUT/'timing'/n).glob('*/row.json') if json.loads(f.read_bytes())['payloads']!=json.loads((OUT/'timing'/'base'/f.parent.name/'row.json').read_bytes())['payloads']]
    with ProcessPoolExecutor(2) as pool:
        results=dict(pool.map(test,[(n,k) for k in keys]))
    (OUT/n/'proof.json').write_text(json.dumps(results,indent=2))
    print(n,len(results))
