# SPDX-License-Identifier: MIT
"""Byte comparison against 1406 using the host compiler only for slot stress."""
from prepare_fps1407 import OUT,PREVIOUS,REPO
from pathlib import Path
from hashlib import sha256
import os,subprocess,json

def main():
    gcc=Path('C:/altera_lite/25.1std/questa_fse/gcc-7.4.0-mingw64vc16/bin/gcc.exe')
    env=dict(os.environ,PATH=str(gcc.parent)+os.pathsep+os.environ['PATH'])
    report={}
    for name in ['pages','control','reuse','plain','lazy','early','single']:
        folder=PREVIOUS if name=='pages' else OUT/name
        exe=OUT/('compare-'+name+'.exe')
        flags=[] if name in ('pages','control','reuse') else ['-DNEW_SLOT']
        # GCC 7 on this host predates -Oz. Strip only the ARM optimization
        # pragma in the private host copy, never in the firmware tree.
        code=(folder/'debug/link/src/nes_resident211.c').read_bytes()
        assert code.count(b'#pragma GCC optimize ("Oz")')==1
        (OUT/'resident_host.inc').write_bytes(code.replace(b'#pragma GCC optimize ("Oz")',b''))
        cmd=[str(gcc),'-std=gnu11','-O2','-I',os.path.relpath(OUT),'-I',os.path.relpath(folder/'debug/link/src'),
             'tools/resident_fps1407.c',*flags,'-o',os.path.relpath(exe)]
        subprocess.run(cmd,env=env,check=True,cwd=REPO)
        buf=subprocess.run([str(exe)],env=env,capture_output=True,check=True).stdout
        if name=='pages':reference=buf
        assert buf and buf==reference,name
        report[name]=dict(frames=96*7,bytes=len(buf),sha256=sha256(buf).hexdigest())
        print(name,report[name],flush=True)
    (OUT/'collision.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
