# SPDX-License-Identifier: MIT
"""Gate delivery on the actual 1270 failure signature and late-data controls."""
from package_nes_launch1266 import firmware,check_debug_image,sha
from package_nes_trace1270 import read_trace,encode
from build_nes_receipt1271 import stage
from report_nes_status1261 import fit_report,cart,contents
from menu_nes_live1264 import expand
from pathlib import Path
import tempfile,sys,zipfile,json,zlib,re

def validate(root,logs):
    def data(name,extension):
        return (logs/f"nes-{name}-debug1270.{extension}").read_bytes()
    signature=read_trace(data("frame","bin"))
    assert signature["code"]==24 and signature["generation"]==3 and signature["next_token"]==34
    assert signature["observer_word"]=="0xf9be" and data("stop","bin")[38:40]==b"\xbe\xf9"
    assert signature["abort_fetch"] and signature["last_bus"]=="0xa1be"
    assert b"frames=2 gen=2 stop=1" in data("game-last","txt")
    times={k.decode():int(v) for k,v in re.findall(rb"stage=(\w+).*?elapsed_ms=(\d+)",data("progress","txt"))}
    elapsed=times["DISPLAY_STOPPED"]-times["DISPLAY_NEXT"]
    assert elapsed==1200 and times["MENU_PREPARED"]>times["STOP_DONE"]
    trace=(root/"rtl01/run.log").read_text(errors="replace")
    assert "Fatal:" not in trace and "Errors: 1" not in trace
    passes=re.findall(r"# PASS1271 mode=(\d+) late=(\d+) retired=(\d+)",trace)
    assert passes==[tuple(map(str,x)) for x in ([(8,0,1),(0,1,0)]+[(8,i,1) for i in range(4)]+
                                            [(i,2,int(i==7)) for i in range(1,8)])]
    failure=trace.split("# PASS1271")[1]
    for k,cmd in zip(("rejected","after","output"),("D2","D0","E0")):
        assert signature[k]["crc_ok"] and "# "+cmd+" "+signature[k]["raw"] in failure
    assert trace.count("# D2 d6030021fecbc1")==6
    cpu_tests={}
    for count in (0,1):
        for fault in range(2+count):
            tag=f"map-{count}-{fault}"
            rows=(root/(tag+".txt")).read_text().splitlines()
            assert sum(line.endswith("receipt 1") for line in rows)==int(fault!=2)
            assert rows[-1].endswith("abort" if fault else "ack")
            if not fault:assert 225<=int(rows[-1].split()[1])<=246
            assert [int(r.split()[-1]) for r in rows if " map " in r]==[0,1,256,257,512,768,768]*count
            cpu_tests[tag]=rows[-1]
    fit=root/"fit01"
    def files(d):
        return {p.relative_to(d).as_posix():p.read_bytes() for p in d.rglob("*") if p.is_file()}
    new=files(fit/"inputs")
    old=files(root.parent/"nes-window1270/fit01/inputs")
    with tempfile.TemporaryDirectory() as tmp:
        stage(Path(tmp)/"src")
        assert new==files(Path(tmp)/"src")
    changed={k for k in new if new[k]!=old[k]}
    assert new.keys()==old.keys() and changed=={"nes_window1207.sv"}
    image=contents(fit/"inputs")
    assert image[7168+0x1ba:7168+0x1bf]==bytes.fromhex("a9018d6a60")
    cpu=cart(image)
    hw=fit_report(fit,new,cpu,cpu,0)
    del hw["idle_bytes"]
    hw["rtl"]={k:sha(new[k]) for k in changed}
    pin=[]
    live={}
    for mode in ("debug","release"):
        a=json.loads((root/f"obj/live-{mode}.json").read_text())
        assert a["stopped"] and a["packets"]==195 and a["verified"]==(393216 if mode=="debug" else 0)
        live[mode]=a
        src=root.parent/("nes-window1270" if mode=="debug" else "nes-window1266")
        path=f"obj/{mode}/candidate/image.elf"
        assert (root/path).read_bytes()==(src/path).read_bytes()
        for n in (210000,630000):
            a=json.loads((root/f"obj/{mode}/pin{n}/arm.json").read_text())
            assert a["offset"]==n and a["warning"]==0 and a["margin"]>=1024
            assert a["packets"]==199 and a["menu_crc32"]=="0xc014b571"
            assert a["menu"][-1]["read"]==a["menu"][-1]["write"]==65536
            pin.append(dict(mode=mode,**{k:a[k] for k in ("offset","packets","margin","menu_crc32")}))
    return dict(board=hw,live=live,menu=pin,observed1270=signature,run_ms=elapsed,
                receipt_tests=len(passes),mesen=cpu_tests,scope="Synthetic 203B title tail, journal begins at DRAIN. Scripted cartridge registers in Mesen. Separate ARM loader/STOP/menu fixtures. The hardware capture does not sample /WR data timing or prove the exact cause.")

def archive(root,bits,mode):
    with zipfile.ZipFile(root.parent/f"nes-window1270/handoff/NES-1270-SMB3-J-{mode}-SD-ROOT.zip") as z:
        data={k:z.read(k) for k in z.namelist() if k.startswith("sd2snes/")}
        assert len(data)==6 and json.loads(z.read("manifest.json"))["files"]=={k:sha(v) for k,v in data.items()}
    k="sd2snes/firmware.stm"
    prior=data[k]
    if mode=="DEBUG":
        fw=firmware(root.parent/"nes-window1270","debug",edition=1271)
        check_debug_image(fw,1271,prior)
        assert b"T270" in fw[512:]
        assert fw[512:]==prior[512:].replace(b"debug1270",b"debug1271").replace(b"DEBUG1270",b"DEBUG1271")
    else:
        assert mode=="RELEASE"
        assert prior[512:]==(root.parent/"nes-window1266/obj/release/candidate/image.bin").read_bytes()
        fw=prior[:4]+zlib.crc32(b"RELEASE1271").to_bytes(4,"little")+prior[8:]
    crc=zlib.crc32(fw[512:])
    assert fw[:4]==b"STM3" and len(fw)<=212992 and fw[4:8]!=prior[4:8]
    assert [int.from_bytes(fw[i:i+4],"little") for i in (4,8,12,16)]==[
        zlib.crc32((mode+"1271").encode()),len(fw)-512,crc,crc^0xffffffff]
    data[k]=fw
    data["sd2snes/nes-m4b.bi3"]=bits
    manifest=dict(mode=mode.lower(),version=1271,diagnostic_only=False,rom_crc32="5a04eed7",stm3_version=fw[4:8][::-1].hex(),
                  files={k:sha(v) for k,v in data.items()})
    data["manifest.json"]=(json.dumps(manifest,indent=2)+"\n").encode()
    data["README-KO.txt"]=f"""NES 1271 {mode} · 슈퍼마리오 3 일본판 쓰기 타이밍 시험용
기존 SD를 백업하고 전원을 완전히 끈 뒤 한 판본의 sd2snes 폴더만 SD 루트에 덮어씁니다.
DEBUG를 먼저 사용합니다. firmware.stm과 nes-m4b.bi3를 함께 갱신합니다.
파일 CRC32 5a04eed7인 일본판을 선택하고 입력 없이 메뉴로 돌아올 때까지 기다립니다.
DEBUG는 60초 제한입니다. 다음 실행 전에 nes-frame-debug1271.bin과 같은 번호의 stop, game-last, progress를 복사합니다.
RELEASE는 시간 제한과 진단 로그가 없습니다. DEBUG에서 타이틀과 스테이지 진입을 확인한 후 시험하세요.
다른 게임은 기존 안정판을 사용하세요. 게임, 세이브, RESTORE는 포함하지 않습니다.
""".encode("utf-8-sig")
    out=root/f"handoff/NES-1271-SMB3-J-{mode}-SD-ROOT.zip"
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
        result=validate(root,Path(sys.argv[2]))
        bits=(root/"verified01/nes-m4b.bi3").read_bytes()
        assert bits==encode(root)
        result["packages"]=[archive(root,bits,m) for m in ("DEBUG","RELEASE")]
        Path("analysis/nes-window1271.json").write_text(json.dumps(result,indent=2)+"\n")
        print([p["sha256"] for p in result["packages"]])
