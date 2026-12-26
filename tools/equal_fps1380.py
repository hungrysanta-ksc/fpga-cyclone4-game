# SPDX-License-Identifier: MIT
"""Independent expansion of literal, word and OAM commands on the two ARM links."""
from flow_fps1380 import *
from check_nes_hybrid1275 import V

def capture(fw,mode,seq):
    l=layout(fw,mode)
    t=ref.Replay(fw,mode,l)
    t.restart(seq)
    report=[]
    for g in range(1,4):
        start=len(t.trace)
        assert t.play_frame(g) and t.peer.active_gen==g and t.peer.sent==t.peer.retired
        tr=t.trace[start:]
        expected=bytes(t.uc.mem_read(V+l['nes_native_video165']['oam'],544))
        expanded=[{} for _ in range(6)]
        wirebytes=[0]*6
        for tx in tr:
            if tx[0]!=225:continue
            p=tx[1:-2]
            op,section=p[:2]
            if op in (1,3,7):continue
            assert op in (2,4,5,8) and section in (2,3,4,5),(op,section)
            word=lambda i:int.from_bytes(p[i:i+2],'little')
            assert word(8)==g and word(12)==len(p)-16
            data=p[16:]
            if op!=2:
                assert len(data)==(4 if op==8 else 2) and word(14)%len(data)==0
                data*=word(14)//len(data)
            for i,v in enumerate(data,word(10)):
                assert i not in expanded[section]
                expanded[section][i]=v
            wirebytes[section]+=len(tx)
        assert expanded[4]==dict(enumerate(expected))
        digest=sha256()
        for part in expanded:
            digest.update(repr(sorted(part.items())).encode())
        digest.update(repr(sorted(ref.decode(tr).items())).encode())
        report.append(dict(wire=wirebytes[2:],digest=digest.hexdigest()))
    return report

def check(end,target):
    orig=ref.far.state
    with patch.object(ref.far,'state',lambda key:capture_fps1380.state(key) if (OUT/'capture'/(key+'.trace')).exists() else orig(key)):
        seq,flat,_=frames(abs(end),end<0)
    base=capture(BASE,'debug',flat)
    row={'base':base}
    for version,mode in [('four','debug'),(target,'debug'),(target,'release')]:
        q=capture(OUT/version,mode,seq)
        assert [r['digest'] for r in q]==[r['digest'] for r in base]
        row[version+mode]=q
    assert base==row['fourdebug'] and row[target+'debug']==row[target+'release']
    print(end,base[-1]['wire'],q[-1]['wire'],flush=True)
    return row
if __name__=='__main__':
    data={k:check(k,sys.argv[1]) for k in (1470,-1470,2910,2970,-2970,3000)}
    (OUT/sys.argv[1]/'equal.json').write_text(json.dumps(data,indent=2))
