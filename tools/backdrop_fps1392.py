# SPDX-License-Identifier: MIT
"""Test the recently admitted screen-off sample through the ARM links.
Feed dirty flags conservatively and verify the next visible frame as well."""
from prepare_fps1392 import OUT,LAST,BASE,sys
from capture_fps1391 import state
from scene_fps1379 import probes,inspect,ref,patch,trial,pattern
from verify_fps1392 import capture
from flow_fps1380 import frames,wire
from replay_fps1389 import narrow
import flow_fps1380 as flow
import json

def verify(arm,timed=False):
    root=OUT/'fit01'
    pins=root/'wide1'
    k='u1829'
    def parts(key):
        return ref.fields(key,OUT=pins if key==k else LAST/'bus/wide1',edition=1117)
    def chr_image(key):
        if key!='u1829':return state(key)[784:4880]
        # A held snapshot before the first on-edge CHR write. Completely
        # disabled BG/OBJ must not expose any of the previously visible tiles.
        data=bytearray(state('u1827')[784:4880])
        for f,i,b,d,_ in json.loads((LAST.parent/'nes-window1390/capture/writes.json').read_bytes()):
            if i>=0 and (f==1828 or (f==1829 and d<7*341+257)):data[i]=b
        return data
    record={}
    live=json.loads((root/k/'d1.json').read_bytes())
    visible=json.loads((LAST/'bus/u1827/d1.json').read_bytes())
    record['blocks']=len(live[k])
    record['parts']=list(map(len,parts(k)))
    with patch.object(probes,'inspect',inspect),patch.object(ref,'SRC',pins),patch.object(ref,'pattern',chr_image),patch.object(ref,'part',parts):
        if timed:
            import replay_fps1389 as clock
            with patch.dict(wire,{**visible,**live}),patch.object(flow,'parts',parts):
                stream,_,delays=frames(1829,sequence=(1825,1827,1829))
            seq=narrow(stream,[[],list(range(32))])
            slots=[tuple(map(int,r.split())) for r in (pins/'u1829-slots.txt').read_text().splitlines()]
            slots=[(a-714736,b-714736) for a,b in slots if a>714736]
            results={}
            for mode in ('debug','release'):
                for ready in (12000,19000):
                    dst=arm/f'blank-{mode}-{ready}'
                    v=clock.measure(arm,mode,seq,slots,delays,ready,dst)
                    print(mode,ready,v['d2'],v['seal'],v['consumer']['line'],v['consumer']['vb'],v['consumer']['ack_interval_ms'],flush=True)
                    results[mode+str(ready)]=v
            (arm/'blank-time.json').write_text(json.dumps(results,indent=2))
            return
        for mode in ('debug','release'):
            row=record[mode]=trial(arm,k,mode)
            print(row,flush=True)
            assert not row['reconstructed_mismatches']
        assert record['debug']==record['release']
        with patch.dict(wire,{**visible,**live}),patch.object(flow,'parts',parts):
            stream,flat,_=frames(1827,sequence=(1825,1829,1827))
        seq=narrow(stream,[list(range(32))]*2)
        record['cold']=capture(BASE,'debug',flat)
        for mode in ('debug','release'):
            rc=record['sandwich_'+mode]=capture(arm,mode,seq)
            assert [v['digest'] for v in rc]==[v['digest'] for v in record['cold']]
        assert record['sandwich_debug']==record['sandwich_release']
    (arm/'backdrop.json').write_text(json.dumps(record,indent=2))

if __name__=='__main__':verify(OUT/sys.argv[1],len(sys.argv)>2)
