# SPDX-License-Identifier: MIT
from prepare_fps1402 import OUT, BASE, sys
from verify_fps1380 import verify
from equal_fps1380 import capture, ref, patch, frames, capture_fps1380, OUT as RAW
import json

from equal_fps1380 import layout,V,sha256

def capture(fw,mode,seq):
    l=layout(fw,mode)
    t=ref.Replay(fw,mode,l)
    t.restart(seq)
    report=[];prior=[]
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
            if op==9:
                assert g==3 and section==4 and len(p)==132 and not expanded[3] and not expanded[4]
                assert int.from_bytes(p[16+112:],'little')==1 and p[8:16]==bytes((3,0,0,0,116,0,0,0))
                assert prior[0][0]==prior[1][0] and prior[0][1][112:]==prior[1][1][112:]
                expanded[3]=dict(enumerate(prior[0][0]))
                expanded[4]=dict(enumerate(p[16:128]+prior[0][1][112:]))
                wirebytes[4]+=len(tx)
                continue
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
        pal=bytes(t.uc.mem_read(V+l['nes_native_video165']['cgram'],512))
        assert expanded[3]==dict(enumerate(pal))
        prior.append((pal,expected))
        digest=sha256()
        for part in expanded:
            digest.update(repr(sorted(part.items())).encode())
        digest.update(repr(sorted(ref.decode(tr).items())).encode())
        report.append(dict(wire=wirebytes[2:],digest=digest.hexdigest()))
    return report

def compare(root):
    rows={}
    orig=ref.far.state
    with patch.object(ref.far,'state',lambda k:capture_fps1380.state(k) if (RAW/'capture'/(k+'.trace')).exists() else orig(k)):
        for end in (1470,-1470,2910,2970,-2970,3000):
            seq,flat,_=frames(abs(end),end<0)
            base=capture(BASE,'debug',flat)
            data=rows[end]={'base':base}
            for mode in ('debug','release'):
                after=capture(root,mode,seq)
                assert [x['digest'] for x in after]==[x['digest'] for x in base]
                data[root.name+mode]=after
            assert data[root.name+'debug']==data[root.name+'release']
            print(end,base[-1]['wire'],after[-1]['wire'],flush=True)
    (root/'equal.json').write_text(json.dumps(rows,indent=2))

if __name__=='__main__':
    root=OUT/sys.argv[1]
    for task in sys.argv[2:]:
        if task=='windows':
            import results_fps1384 as r
            with patch.object(r,'OUT',OUT),patch.object(r,'BASE',BASE),patch.object(r,'capture',capture):
                data=r.equality(root.name)
                assert 2779 in data and 2873 in data
                (root/'windows.json').write_text(json.dumps(data,indent=2))
        elif task=='equal':compare(root)
        elif task=='more':
            import scene_fps1379 as transition, sample_fps1378 as samples
            with patch.object(transition,'BASE',BASE),patch.object(samples,'BASE',BASE):
                transition.verify(root)
                samples.samples(root)
        else:
            assert task in ('checks','pixels','banks','cross','loan')
            verify(root,task,1402,BASE)
