# SPDX-License-Identifier: MIT
"""Regression test for an STM3 image that keeps its predecessor's update ID."""
import json
from pathlib import Path
from zipfile import ZipFile
from package_nes_launch1266 import check_debug_image,sha

def read(root,n):
    path=root/f"nes-window{n}/handoff/NES-{n}-SMB3-J-DEBUG-SD-ROOT.zip"
    with ZipFile(path) as z:
        assert z.testzip() is None
        manifest=json.loads(z.read("manifest.json"))
        assert manifest["version"]==n
        data={name:z.read(name) for name in z.namelist() if name.startswith("sd2snes/")}
        assert manifest["files"]=={name:sha(v) for name,v in data.items()}
    fw=data.pop("sd2snes/firmware.stm")
    ident=f"{int.from_bytes(fw[4:8],'little'):08x}"
    if n==1268:assert manifest["stm3_version"]==ident
    print(n,ident,len(fw),sha(fw))
    return fw,data

def reject(image,n,previous,reason):
    try:check_debug_image(image,n,previous)
    except ValueError as e:assert reason in str(e),e
    else:raise AssertionError("invalid firmware passed")

def main(root):
    old,base=read(root,1266)
    broken,original=read(root,1267)
    new,current=read(root,1268)
    assert base==original==current
    check_debug_image(old,1266)
    reject(broken,1267,old,"reuses")
    reject(broken,1267,None,"identity")
    for prior in (old,broken):
        check_debug_image(new,1268,prior)
        reject(new[:4]+prior[4:8]+new[8:],1268,prior,"reuses")
    reject(new[:-1]+bytes([new[-1]^1]),1268,old,"checksum")
    assert new[512:]==broken[512:].replace(b"debug1267",b"debug1268").replace(b"DEBUG1267",b"DEBUG1268")
    assert b"D067" in new[512:] and b"1266" not in new[512:] and b"1267" not in new[512:]
    print("PASS matching debug labels, new update ID, unchanged diagnostic code and boards")

if __name__=="__main__":
    main(Path(__file__).resolve().parents[2]/"probes")
