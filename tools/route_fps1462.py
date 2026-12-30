# SPDX-License-Identifier: MIT
"""Classify all release paths, checking actual linked routes and prior images."""
from prepare_fps1462 import ARM,SOURCES,BASE,OUT,TARGETS
from targets_cart1457 import classify,Machine,fat16,route
from nes_library1458 import index
from zipfile import ZipFile
from package_boards1311 import encode
import json,re

def audit():
    paths={}
    for mode in ('debug','release'):
        with ZipFile(BASE/f'handoff/NES-1461-{mode.upper()}-SD-ROOT.zip') as z:
            names=[n for n in z.namelist() if n.startswith('sd2snes/nes-')]
            assert len(names)==42
            for name in names:
                k=name[12:-4]
                if k=='chrram' and mode=='debug':k='chrram-debug'
                b=SOURCES[k]
                raw=encode((b.parent/'board.rbf').read_bytes()) if b.name=='inputs' else (b.parent/Path(name).name).read_bytes()
                assert raw==z.read(name),k
                live=re.sub(r'\s+','',(b/'nes_live_joint.sv').read_text())
                if k in TARGETS:kind='convert'
                elif '.retire(plan_closed204&&retire_permitted204)' in live:kind='early'
                elif 'assignsnapshot_ready=1;' in live:kind='constant_ready'
                else:
                    assert 'snapshot_ready' not in live and 'scanline!=7||cycle!=257||!hold_core' in live,k
                    kind='no_hold'
                assert '.start_permitted(export_permitted204||reader_drained204)' in live
                assert '.ack_accept(native_ack_data[16]&&export_permitted204)' in live
                paths[k]=kind
    assert len(paths)==43
    roots=[root/mode/'link/src' for root in (BASE/'trial',ARM) for mode in ('debug','release')]
    machines=[Machine(r,fat16()) for r in roots]
    samples={k:[] for k in paths if k!='chrram-debug'}
    skipped=0
    for crc,(_,files) in index().items():
        raw=files[0].read_bytes()
        ids={classify(m,raw[:16],len(raw)) for m in machines}
        assert len(ids)==1
        if 0 in ids:
            skipped+=1
            continue
        choices={route(r,raw) for r in roots}
        assert len(choices)==1
        chosen,k=choices.pop()
        assert chosen in ids
        samples[k].append(files[0].name)
    assert all(samples.values())
    (OUT/'samples.json').write_text(json.dumps(samples,ensure_ascii=False),encoding='utf-8')
    counts={k:len(v) for k,v in samples.items()}
    result=dict(accepted=sum(counts.values()),skipped=skipped,initial_routes=counts,
                crc_overrides_excluded=True,paths=paths)
    (OUT/'routes.json').write_text(json.dumps(result))
    print(result['accepted'],skipped)
    for k in TARGETS:
        if k in samples:print(k,samples[k][0])

if __name__=='__main__':audit()
