# SPDX-License-Identifier: MIT
"""Collect only failure-path diagnostics. No retries of D2 or D3."""
from package_nes_launch1266 import firmware,check_debug_image,sha
from package_nes_reject1267 import status
from build_nes_trace1270 import stage
from report_nes_status1261 import fit_report,cart,contents
from menu_nes_live1264 import expand
from pathlib import Path
import tempfile,sys,zipfile,json,zlib,subprocess,shutil

def read_trace(data):
    p=data[-60:]
    if p[:4]!=b"T270":return None
    w=lambda i:int.from_bytes(p[i:i+2],"little")
    r=dict(code=p[4],rejected=status(p[5:12],214),generation=w(12),next_token=w(14),
           state=p[16],patches=p[17],records=w(18),rows=w(54),objects=w(56),exceptions=w(58))
    if p[53]>=1:r["after"]=status(p[20:27],214)
    if p[53]>=2:r["output"]=status(p[27:46],247)
    if p[53]>=3:
        r["spi73"]=p[46:53].hex()
        if p[46]==230 and p[52]==3:
            v=int.from_bytes(p[50:52],"big")
            r["observer_word"]=hex(v)
            # This is a bus address sample, not an instruction trace.
            if v&0xf800:
                r.update(abort_fetch=bool(v&32768),abandon=bool(v&16384),storage=bool(v&8192),
                         native=bool(v&4096),direct=bool(v&2048),last_bus=hex(0xa000+(v&2047)))
    return r

def validate(root):
    results=[]
    for kind in ("fault","crc"):
        for code in (21,24,27):
            r=read_trace((root/f"{kind}-{code}.bin").read_bytes())
            assert r["code"]==code and r["generation"]==3
            assert r["rejected"]["crc_ok"]==(kind=="fault")
            if kind=="fault":assert r["rejected"]["fault"]
            assert r["after"]["crc_ok"] and r["output"]["restart"]==1 and r["last_bus"]=="0xa2a1"
            results.append(r)
    tests=(root/"rtl02/run.log").read_text(errors="replace")
    assert "PASS1270" in tests and tests.count("# TRACE1270")==6 and "Fatal:" not in tests
    pin=[]
    for n in (210000,630000):
        a=json.loads((root/f"obj/debug/pin{n}/arm.json").read_text())
        assert a["offset"]==n and a["warning"]==0 and a["margin"]>=1024
        assert a["packets"]==199 and a["menu_crc32"]=="0xc014b571"
        assert a["menu"][-1]["read"]==a["menu"][-1]["write"]==65536
        pin.append({k:a[k] for k in ("offset","packets","margin","menu_crc32")})
    live=json.loads((root/"obj/live-debug.json").read_text())
    assert live["stopped"] and live["packets"]==195 and live["verified"]==393216
    fit=root/"fit01"
    def files(d):
        return {p.relative_to(d).as_posix():p.read_bytes() for p in d.rglob("*") if p.is_file()}
    new=files(fit/"inputs")
    old=files(root.parent/"nes-window1269/fit04/inputs")
    with tempfile.TemporaryDirectory() as tmp:
        stage(Path(tmp)/"src")
        assert new==files(Path(tmp)/"src")
    changed={k for k in new if new[k]!=old[k]}
    assert new.keys()==old.keys() and changed=={"nes_live_joint.sv","fxpak_nes_screen137_top.sv","nes_screen_status151.sv"}
    cpu=cart(contents(fit/"inputs"))
    hw=fit_report(fit,new,cpu,cpu,0)
    del hw["idle_bytes"]
    hw["rtl"]={k:sha(new[k]) for k in sorted(changed)}
    return dict(board=hw,live=live,menu=pin,synthetic=results,scope="Synthetic ARM failure injections and separate SPI73 bus replay. Not an observed 1269 reply or a gameplay fix.")

def encode(root):
    dest=root/"verified01"
    dest.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        shutil.copyfile(root/"fit01/output_files/board.sof",wd/"board.sof")
        with (dest/"cpf.log").open("wb") as log:
            subprocess.run(["C:/altera_lite/25.1std/quartus/bin64/quartus_cpf.exe","-c","board.sof","board.rbf"],
                           cwd=wd,stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run([sys.executable,"-B",Path(__file__).with_name("build_nes_nrom423_bi3.py"),
                        "--input",wd/"board.rbf","--out",wd/"nes-m4b.bi3"],check=True)
        bits=(wd/"nes-m4b.bi3").read_bytes()
        assert expand(bits)==(wd/"board.rbf").read_bytes()
        for n in ("board.sof","board.rbf","nes-m4b.bi3"):shutil.copyfile(wd/n,dest/n)
        return bits

def archive(root,bits,mode):
    with zipfile.ZipFile(root.parent/f"nes-window1269/handoff/NES-1269-SMB3-J-{mode}-SD-ROOT.zip") as z:
        data={k:z.read(k) for k in z.namelist() if k.startswith("sd2snes/")}
        assert len(data)==6 and json.loads(z.read("manifest.json"))["files"]=={k:sha(v) for k,v in data.items()}
    k="sd2snes/firmware.stm"
    prior=data[k]
    if mode=="DEBUG":
        fw=firmware(root,"debug",edition=1270)
        check_debug_image(fw,1270,prior)
        assert b"T270" in fw[512:]
    else:
        assert mode=="RELEASE"
        fw=prior[:4]+zlib.crc32(b"RELEASE1270").to_bytes(4,"little")+prior[8:]
    crc=zlib.crc32(fw[512:])
    assert fw[:4]==b"STM3" and len(fw)<=212992 and fw[4:8]!=prior[4:8]
    assert [int.from_bytes(fw[i:i+4],"little") for i in (4,8,12,16)]==[
        zlib.crc32((mode+"1270").encode()),len(fw)-512,crc,crc^0xffffffff]
    data[k]=fw
    data["sd2snes/nes-m4b.bi3"]=bits
    manifest=dict(mode=mode.lower(),version=1270,diagnostic_only=True,rom_crc32="5a04eed7",stm3_version=fw[4:8][::-1].hex(),
                  files={k:sha(v) for k,v in data.items()})
    data["manifest.json"]=(json.dumps(manifest,indent=2)+"\n").encode()
    data["README-KO.txt"]=f"""NES 1270 {mode} · 슈퍼마리오 3 일본판 진단용
기존 SD를 백업하고 전원을 완전히 끈 뒤 한 판본의 sd2snes 폴더만 SD 루트에 덮어씁니다.
DEBUG를 먼저 사용합니다. firmware.stm과 nes-m4b.bi3를 함께 갱신합니다.
파일 CRC32 5a04eed7인 일본판을 선택하고 입력 없이 메뉴로 돌아올 때까지 기다립니다.
DEBUG는 60초 제한입니다. 다음 실행 전에 nes-frame-debug1270.bin과 같은 번호의 stop, game-last, progress를 복사합니다.
RELEASE는 시간 제한과 진단 로그가 없습니다. 수신 오류 원인을 찾는 단계라 같은 증상이 발생할 수 있습니다.
다른 게임은 기존 안정판을 사용하세요. 게임, 세이브, RESTORE는 포함하지 않습니다.
""".encode("utf-8-sig")
    out=root/f"handoff/NES-1270-SMB3-J-{mode}-SD-ROOT.zip"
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
    if root.is_file():print(json.dumps(read_trace(root.read_bytes()),indent=2))
    else:
        result=validate(root)
        bits=encode(root)
        result["packages"]=[archive(root,bits,m) for m in ("DEBUG","RELEASE")]
        Path("analysis/nes-window1270.json").write_text(json.dumps(result,indent=2)+"\n")
        print([p["sha256"] for p in result["packages"]])
