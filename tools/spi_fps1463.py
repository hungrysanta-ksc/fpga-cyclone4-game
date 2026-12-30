# SPDX-License-Identifier: MIT
"""Qualify byte-identical families of the shipping 1462 SPI endpoints."""
import json,sys,re
from loader_cart1102 import run as simulate
from hashlib import sha256
from pathlib import Path
from image_fps1462 import SOURCES,TARGETS,fit_for,OUT as BASE
from spi_fps1414 import PARTS,run
OUT=BASE.parent/'nes-window1463'
ARM=OUT/'trial'
LONG=OUT/'long'
def boards():
    keys=json.loads((BASE/'routes.json').read_bytes())['paths']
    return {k:fit_for(k)/'inputs' if k in TARGETS else SOURCES[k] for k in keys}
def groups():
    g={}
    for k,b in boards().items():
        sig=tuple(sha256((b/(f+'.sv')).read_bytes()).hexdigest() for f in PARTS)
        g.setdefault(sig,[]).append(k)
    return g

def mxr(b,d):
    # The MXR D2 diagnostic return contains the synchronized discard class.
    # The older common bench leaves this additional input floating.
    assert '.drop1386(drop1386)' in (b/'nes_live_joint.sv').read_text()
    bench=Path(__file__).resolve().parents[1]/'tests/nes-functional/spi1277_tb.sv'
    for drop in range(4):
        tb=bench.read_text().replace('source(`COMMON,',f"source(`COMMON,.drop1386(2'd{drop}),")
        log=simulate('mxr'+str(drop),b,'spi1277_tb',tb,' '.join(PARTS),OUT=d,timeout=300)
        samples=re.findall(r'^# PASS phase=(\d+) half_ps=(\d+)',log,re.M)
        assert [(int(i),int(t)) for i,t in samples]==[(i,190476 if i<8 else 95238) for i in range(16)]
        assert '# Errors: 0,' in log
        print('PASS MXR',drop,flush=True)

def check():
    selected={}
    for sig,keys in groups().items():
        k=keys[0]
        b=boards()[k]
        try:
            d=OUT/k
            d.mkdir(exist_ok=True)
            if k=='mxr':
                mxr(b,d)
                selected[k]=keys
                continue
            from tempfile import TemporaryDirectory
            from shutil import copyfile
            with TemporaryDirectory(dir=d) as tmp:
                for part in PARTS:
                    name=part+'.sv'
                    copyfile(b/name,Path(tmp)/name)
                r=run(k,family=Path(tmp).name,base=OUT)
            assert sig==tuple(r['sources'][f+'.sv'] for f in PARTS)
            selected[k]=keys
            print('verified',keys,flush=True)
        except Exception as e:
            print('FAIL',keys,str(e)[-480:],flush=True)
    (OUT/'passes.json').write_text(json.dumps(selected))
    assert len(selected)==len(groups())

if __name__=='__main__':
    if sys.argv[1:]==['mxr']:mxr(boards()['mxr'],OUT/'mxr')
    else:check()
