# SPDX-License-Identifier: MIT
"""Rebuild only from the traced active RBF inputs, retaining prior receiver ECOs."""
import json
import sys
from shutil import copytree
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
from receiver1458 import apply, read, prior, program
from prepare_cart1457 import OUT as PREV, MODES, REPO

OUT=PREV.parent/'nes-window1458'
ARM=OUT/'candidate'
AUDIT=json.loads((PREV/'audit.json').read_bytes())
MISSING=set(AUDIT['unguarded'])-{'mxr'}
NAMES=set(AUDIT['boards'])
DATA=OUT/'images'
PROBES=OUT.parent
# First builds have a normal-only receiver. Its ROM alone is updated
# from the verified routed project after testing both types of table.
SECOND={'lag','chrram','chrram-debug','jbk','cool','m5f','m5u','m5w'}


def base(name, mode='release'):
    if name=='mxr':
        return PREV/'fit'
    record=AUDIT['boards'][name]
    return PROBES/record.get(mode,record['release'])['fit']


def prepare(label):
    name=label.split('-')[0]
    mode='debug' if label=='chrram-debug' else 'release'
    assert name in NAMES and label in (name,'chrram-debug')
    folder=DATA/label
    source=base(name,mode)/'inputs'
    tree=folder/'board'
    copytree(source,tree)
    live=tree/'nes_live_joint.sv'
    wire=b'.rom_ready(rom_ready),.rom_request(rom_request)'
    guarded=wire.replace(b'(rom_ready)',b'(rom_ready && !state_sleep)')
    if name in MISSING:
        data=live.read_bytes()
        assert data.count(wire)==1
        live.write_bytes(data.replace(wire,guarded))
    assert live.read_bytes().count(guarded)==1
    if name!='lag':
        apply(tree,name,mode,raw=label not in SECOND)
    assert read(tree)==program(name,mode,raw=label not in SECOND)
    changes={str(p.relative_to(tree)) for p in tree.rglob('*') if p.is_file()
             and p.read_bytes()!=(source/p.relative_to(tree)).read_bytes()}
    assert changes==({'nes_live_joint.sv'} if name in MISSING else set()) | (
        {'sink-program.hex'} if name!='lag' else set()),(name,changes)
    print(label,changes,flush=True)


def compact(label):
    from compact1458 import apply as shrink
    name=label.split('-')[0]
    mode='debug' if label=='chrram-debug' else 'release'
    tree=DATA/label/'compact'
    copytree(DATA/label/'board',tree)
    if label in SECOND:
        apply(tree,name,mode,raw=True)
    assert read(tree)==program(name,mode,raw=True)
    shrink(tree)


if __name__=='__main__':
    for n in sys.argv[1:]:
        if n.startswith("compact:"):
            compact(n[8:])
        else:
            prepare(n)
