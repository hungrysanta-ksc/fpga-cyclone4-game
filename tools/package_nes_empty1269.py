# SPDX-License-Identifier: MIT
"""Build a matched NES board / CPU pair. No game or save data in the archives."""
from package_nes_launch1266 import firmware,check_debug_image,sha,README
from package_nes_reject1267 import decode
from build_nes_empty1269 import stage,contents
from report_nes_status1261 import fit_report,cart
from menu_nes_live1264 import expand
from warm_nes_empty1269 import report
from pathlib import Path
import json,subprocess,sys,tempfile,zipfile,zlib,shutil

def validate(root,frame):
    diag=decode(frame.read_bytes())
    assert diag["generation"]==3 and diag["first"]==diag["second"]
    assert diag["first"]["crc_ok"] and diag["output"]["crc_ok"]
    log=(root/"rtl05/run.log").read_text(errors="replace").lower()
    assert log.count("pass1269")==5 and "fatal:" not in log
    assert log.split("# pass1269")[0].count("# d0 "+diag["first"]["raw"])==2
    assert "# e0 "+diag["output"]["raw"] in log.split("# pass1269")[0]
    assert "# d0 d603002100cb03" in log.split("# pass1269")[2]
    tests=(root/"play.log").read_text().splitlines()
    assert len(tests)==14 and tests[0].endswith("abort") and tests[7].endswith("225 ack")
    assert all(t.endswith("ack") for t in tests[8:11]) and all(t.endswith("abort") for t in tests[11:])
    first=(root/"title01.txt").read_text().splitlines()[-4:]
    assert first[-1].endswith("visible 61184 3") and first[-2].endswith("241 display 40 1 1562")
    fit=root/"fit04"
    def tree(d):
        return {p.relative_to(d).as_posix():p.read_bytes() for p in d.rglob("*") if p.is_file()}
    current=tree(fit/"inputs")
    with tempfile.TemporaryDirectory() as tmp:
        stage(Path(tmp)/"src")
        assert current==tree(Path(tmp)/"src")
    old=cart(contents(root.parent/"nes-window1266/fit03/inputs"))
    cpu=cart(contents(fit/"inputs"))
    assert all(cpu==cart(contents(root/name/"inputs")) for name in ("fit01","fit03"))
    hw=fit_report(fit,current,old,cpu,0)
    del hw["idle_bytes"]
    hw["rtl"]={n:sha(current[n]) for n in ("nes_port1207.sv","sink-program.hex","fxpak_nes_screen137_top.sv","board.sdc","cdc576.sdc")}
    return dict(diagnostic=diag,rtl_cases=["old_abort","held_fault_before","held_once","extra_read","second_ack"],
                cpu=tests,reset=first,phases={i:report(i,root) for i in (6,24)},board=hw,
                scope="Generation 3 is a reconstructed post-map fixture. Bus RTL and Mesen CPU checked separately. Recorded 69-frame replay, no physical FPS or end-to-end gameplay claim.")

def encode(root):
    dest=root/"verified04"
    dest.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        shutil.copyfile(root/"fit04/output_files/board.sof",wd/"board.sof")
        with (dest/"cpf.log").open("wb") as log:
            subprocess.run(["C:/altera_lite/25.1std/quartus/bin64/quartus_cpf.exe","-c","board.sof","board.rbf"],
                           cwd=wd,stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run([sys.executable,"-B",Path(__file__).with_name("build_nes_nrom423_bi3.py"),
                        "--input",wd/"board.rbf","--out",wd/"nes-m4b.bi3"],check=True)
        bits=(wd/"nes-m4b.bi3").read_bytes()
        assert expand(bits)==(wd/"board.rbf").read_bytes()
        for n in ("board.sof","board.rbf","nes-m4b.bi3"):shutil.copyfile(wd/n,dest/n)
        return bits

def package(root,mode,bits):
    prev=root.parent/"nes-window1266"
    with zipfile.ZipFile(prev/f"handoff/NES-1266-SMB3-J-{mode}-SD-ROOT.zip") as z:
        data={k:z.read(k) for k in z.namelist() if k.startswith("sd2snes/")}
        assert len(data)==6 and json.loads(z.read("manifest.json"))["files"]=={k:sha(v) for k,v in data.items()}
    k="sd2snes/firmware.stm"
    prior=data[k]
    if mode=="DEBUG":
        fw=firmware(root.parent/"nes-window1267","debug",edition=1269)
        with zipfile.ZipFile(root.parent/"nes-window1268/handoff/NES-1268-SMB3-J-DEBUG-SD-ROOT.zip") as z:
            base=z.read(k)
        check_debug_image(fw,1269,base)
        assert fw[512:]==base[512:].replace(b"DEBUG1268",b"DEBUG1269").replace(b"debug1268",b"debug1269")
    else:
        assert mode=="RELEASE"
        fw=prior[:4]+zlib.crc32(b"RELEASE1269").to_bytes(4,"little")+prior[8:]
    crc=zlib.crc32(fw[512:])
    assert fw[:4]==b"STM3" and len(fw)<=212992 and fw[4:8]!=prior[4:8]
    assert [int.from_bytes(fw[i:i+4],"little") for i in (4,8,12,16)]==[
        zlib.crc32((mode+"1269").encode()),len(fw)-512,crc,crc^0xffffffff]
    data[k]=fw
    data["sd2snes/nes-m4b.bi3"]=bits
    manifest=dict(mode=mode.lower(),version=1269,rom_crc32="5a04eed7",stm3_version=fw[4:8][::-1].hex(),
                  files={k:sha(v) for k,v in data.items()})
    data["manifest.json"]=(json.dumps(manifest,indent=2)+"\n").encode()
    data["README-KO.txt"]=README.replace("1266","1269").encode("utf-8-sig")
    out=root/f"handoff/NES-1269-SMB3-J-{mode}-SD-ROOT.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out,"x",zipfile.ZIP_DEFLATED) as z:
        for name,file in data.items():z.writestr(name,file)
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None and z.namelist()==list(data)
        for name,file in data.items():assert z.read(name)==file
    return dict(archive=out.name,sha256=sha(out.read_bytes()),flash=len(fw),**manifest)

if __name__=="__main__":
    if not __debug__:raise SystemExit("requires assertions")
    root=Path(sys.argv[1])
    result=validate(root,Path(sys.argv[2]))
    bits=encode(root)
    result["packages"]=[package(root,m,bits) for m in ("DEBUG","RELEASE")]
    Path("analysis/nes-window1269.json").write_text(json.dumps(result,indent=2)+"\n")
    print([p["sha256"] for p in result["packages"]])
