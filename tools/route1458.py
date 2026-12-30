# SPDX-License-Identifier: MIT
"""Use a routed program-only update where the actual input tree and Quartus reports survive."""
from boards1458 import DATA, OUT, NAMES, MISSING, base, PROBES
from pathlib import Path
from hashlib import sha256
import os
import re
import json
import sys
from receiver1458 import program,read
from boards1458 import SECOND
from assemble_ff3_1050 import assemble


def routed_project(fit):
    parent = next(p for p in fit.parents if p.name.startswith('nes-'))
    if not (fit/'board.rbf').exists() or not (fit/'board.fit.summary').exists():
        return
    choices=[]
    if (fit/'map.log').exists():
        match=re.search(r'File: (.*?)/rtl/', (fit/'map.log').read_text(errors='replace'))
        if match:
            choices.append(Path(match[1]))
    for d,dirs,files in (() if parent==OUT else os.walk(parent)):
        if 'db' in dirs and 'output_files' in dirs:
            choices.append(Path(d))
        dirs[:]=[s for s in dirs if s not in {'rtl','sys','db','incremental_db','src','link','inputs','output_files','candidate'}]
    for p in choices:
        if not (p/'db').is_dir() or not (p/'board.rbf').is_file():
            continue
        if (p/'board.rbf').read_bytes()!=(fit/'board.rbf').read_bytes():
            continue
        if all((p/'output_files'/n).read_bytes()==(fit/n).read_bytes()
               for n in ['board.sof','board.fit.rpt','board.fit.summary','board.sta.summary','board.sta.rpt']):
            return p


def check(name, perform):
    f=(DATA/name/'fit') if name in SECOND else base(name)
    p=routed_project(f)
    if p is None:
        print(name,'needs FIT',flush=True)
        return False
    source=f/'inputs'
    for item in source.rglob('*'):
        rel=item.relative_to(source)
        if item.is_file() and rel.as_posix() not in ('cdc181.sdc','cdc576.sdc'):
            assert item.read_bytes()==(p/rel).read_bytes(),(name,rel)
    print(name,'exact project',flush=True)
    if not perform:
        return True
    assert name not in MISSING or name in SECOND
    dst=DATA/name
    client=dst/'client'
    client.mkdir(exist_ok=True)
    if name in SECOND:
        tree=name.split('-')[0]
        mode='debug' if name=='chrram-debug' else 'release'
        assert read(source)==program(tree,mode)
        rom=program(tree,mode,raw=True)
    else:
        assert read(dst/'board')==program(name,raw=True)
        rom=read(dst/'board')
    data=b''.join(b'%02x\n'%v for v in rom)
    (client/'sink-program.hex').write_bytes(data)
    assemble(p,dst,f,Path('C:/altera_lite/25.1std/quartus/bin64'))
    meta={key:sha256((p/key).read_bytes()).hexdigest() for key in ('cdc181.sdc','cdc576.sdc','board.rbf')}
    meta['hex']=sha256(data).hexdigest()
    (dst/'route/identity.json').write_text(json.dumps(meta,indent=2))
    return True


if __name__=='__main__':
    if len(sys.argv)>1:
        failures=[]
        import traceback
        for name in sys.argv[1:]:
            try:
                assert check(name,True),name
            except Exception:
                traceback.print_exc()
                failures.append(name)
        assert not failures,failures
    else:
        names=[name for name in sorted(NAMES-MISSING) if check(name,False)]
        (OUT/'eco.json').write_text(json.dumps(names))
