# SPDX-License-Identifier: MIT
"""Boundary check on a linked planner forced to send compact prefixes.
Use a read-only empty E8 peer to isolate packet count and preservation of
unsent records across a destructive in-place receive. Town replay in
village1455.py separately exercises tile receipts and display ACKs.
"""
import json,struct,sys
from village1455 import Clock,OLD,OUT,Limit,layout,offsets,GEN,words


def probe(root,mode):
    linked=Clock(root,mode,layout(root,mode))
    linked.limit=6000 if mode=='debug' and root.name!='long' else 0
    linked.board=0xc8
    linked.generations=[GEN]
    runtime=offsets(root,mode)['nes_native_runtime165']
    return linked,runtime


def case(pair,kind,n,old,malformed=None):
    m,rt=pair
    m.restart([])
    m.peer.generation=GEN
    f=m.layout['nes_plan200']
    p=m.runtime+rt['plan']
    sink=m.runtime+rt['sink']
    l=Limit(m)
    bare=l.exchange
    def endpoint(tx,t):
        if tx[0]!=0xe9:
            return bare(tx,t)
        m.peer.accepted+=1
        # Exercise destructive tx==rx, including all four tail bytes.
        return bytes([0x5a])*len(tx)
    l.exchange=endpoint
    m.uc.mem_write(sink+20,GEN.to_bytes(2,'little'))
    m.uc.mem_write(sink+30,b'\x01')
    zero=kind.startswith('zero')
    groups=[]
    for i in range(n):
        if not i and zero:q=struct.pack('<BH',130,GEN)
        elif kind=='obj':q=struct.pack('<BHHHB',129,GEN,i,103+i,0xff)
        else:q=struct.pack('<BHHH',128,GEN,1+i,200+i)
        groups.append(q)
    raw=b''.join(groups)
    size=len(raw)-(1 if malformed=='size' else 0)
    assert size<=240
    for name,k,w in [('count',n,1),('bytes',size,2),('bank_history',2 if kind=='zero-rom' else 1,1),
                     ('generation',GEN,2),('started',1,1),('obj_start',0 if kind=='obj' else size,1),
                     ('ending',int(malformed=='end'),1),('split1282',2 if malformed=='missing' else int(malformed=='split'),1)]:
        m.uc.mem_write(p+f[name],k.to_bytes(w,'little'))
    m.uc.mem_write(p+f['buffer']+4,raw)
    ok=m.call('nes_plan549_first',[p])
    batches=[q for q in m.trace if q[0]==233]
    counts=[q[3] for q in batches]
    if malformed=='missing':
        assert not ok and not batches and words(m,p+f['error'],1)==4
    elif malformed:
        assert not ok and not batches and words(m,p+f['error'],1)==1,(kind,n,malformed,counts)
    elif old and n>16:
        assert not ok and l.fault and counts==[n],(kind,n,counts)
    else:
        expected=[n] if n<=16 else [15,n-15]
        assert ok and counts==expected and not l.fault,(kind,n,ok,counts)
        assert not words(m,p+f['count'],1) and not words(m,p+f['bytes'],2)
        if kind=='zero-rom':
            groups.insert(expected[0]-1,groups.pop(0))
        assert b''.join(q[4:-4] for q in batches)==b''.join(groups)
        assert m.peer.accepted==len(expected)
    return counts


if __name__=='__main__':
    key=sys.argv[1]
    old=key.startswith('old-')
    root=(OLD.parent if old else OUT.parent)/key.removeprefix('old-')
    report={}
    for mode in (('debug',) if root.name=='long' else ('release','debug')):
        pair=probe(root,mode)
        summary={}
        for kind in ('bg','zero','zero-rom','obj'):
            summary[kind]=[case(pair,kind,n,old) for n in range(14,30)]
            if not old:
                for problem in ('end','split','size','missing'):case(pair,kind,21,old,problem)
                case(pair,kind,30,old,'count')
        report[mode]=summary
        print(key,mode,'PASS',64,'forced and',0 if old else 20,'malformed',flush=True)
    (OUT/(key+'-prefix.json')).write_text(json.dumps(report,indent=2)+'\n')
