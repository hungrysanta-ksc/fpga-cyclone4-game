# SPDX-License-Identifier: MIT
"""Find boards reusing the same mixed snapshot/END contract. Never patch installed sources."""
from prepare_fps1372 import OUT,RTL,REPO,split_snapshot
from audit_boards1366 import folder,NAMES
from collections import Counter
from pathlib import Path
import re,json,shutil,sys
from hashlib import sha256
def classify(b):
    live=(b/'nes_live_joint.sv').read_text()
    if '.can_start(snapshot_ready)' not in live:
        return 'no_snapshot_gate'
    early='.retire(plan_closed204 && retire_permitted204)' in live
    late='.retire(retire_commit204 && retire_permitted204)' in live
    if early==late:return 'check_other_handoff'
    snap=(b/'nes_chr_snapshot.sv').read_text()
    if 'retire_gen==owner' not in snap:return 'separate_owner_check'
    if 'nes_mixed_snapshot1067 #(' not in live:return 'different_storage'
    for name in ('nes_plan_batch206.sv','nes_capture_lease201.sv','nes_native_export203.sv'):
        if (b/name).read_bytes()!=(RTL/'fit/inputs'/name).read_bytes():return 'different_protocol'
    if '.ack_accept(native_ack_data[16]&&export_permitted204)' not in live:return 'check_commit'
    if '.start_permitted(export_permitted204||reader_drained204)' not in live:return 'check_export'
    return 'mixed_applied' if early else 'mixed_candidate'

def discover(root):
    result={}
    for mode in ('debug','release'):
        data=result[mode]={}
        for k in NAMES:
            src=(RTL/'fit' if k=='mxr' else folder(k,mode))/'inputs'
            kind=classify(src)
            live=src/'nes_live_joint.sv'
            row=data[k]=dict(group=kind,live_sha256=sha256(live.read_bytes()).hexdigest())
            if kind=='mixed_candidate':
                dst=root/'candidates'/mode/k
                if not dst.exists():
                    shutil.copytree(src,dst)
                    split_snapshot(dst)
                assert classify(dst)=='mixed_applied'
                before=live.read_bytes()
                after=(dst/live.name).read_bytes()
                assert after.count(b'.retire(plan_closed204 && retire_permitted204)')==1
                assert before.split(b'.retire(retire_commit204')[1]==after.split(b'.retire(plan_closed204')[1]
                row['trial_sha256']=sha256(after).hexdigest()
                row['snapshot_sha256']=sha256((src/'nes_chr_snapshot.sv').read_bytes()).hexdigest()
        print(mode,Counter(x['group'] for x in data.values()),[k for k,v in data.items() if v['group']=='mixed_candidate'])
    assert all(result['debug'][k]['group']==result['release'][k]['group'] for k in NAMES)
    (root/'coverage.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':
    # Inspect a new source tree, including one that already incorporates the fix.
    if sys.argv[1]=='--inspect':
        if len(sys.argv)<3:raise SystemExit('supply one or more board input directories')
        for path in sys.argv[2:]:print(path,classify(Path(path)))
    else:discover(OUT/sys.argv[1])
