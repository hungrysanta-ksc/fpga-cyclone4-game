# SPDX-License-Identifier: MIT
"""Gate delivery on the actual 1272 hardware trace, lease controls, CPU and board results."""
from package_nes_launch1266 import firmware,check_debug_image,sha
from package_nes_trace1270 import read_trace
from test_nes_power1266 import bench
from build_nes_admit1273 import stage
from report_nes_status1261 import fit_report,cart,contents
from menu_nes_live1264 import expand
from pathlib import Path
import tempfile,sys,zipfile,json,zlib,re

def validate(root,logs):
    def data(name,extension):
        return (logs/f"nes-{name}-debug1272.{extension}").read_bytes()
    game=data("game-last","txt")
    assert b"frames=2 gen=3 stop=1" in game and b"rt=4 rx=21" in game
    sig=read_trace(data("frame","bin"))
    assert sig["generation"]==3 and sig["code"]==21 and sig["next_token"]==36 and sig["rows"]==224
    assert sig["state"]==0 and sig["records"]==736 and sig["objects"]==sig["exceptions"]==0
    assert sig["observer_word"]=="0x3b9e" and data("stop","bin")[38:40]==bytes.fromhex("9e3b")
    assert sig["last_bus"]=="0xa39e" and not sig["abort_fetch"] and not sig["abandon"]
    assert sig["output"]["crc_ok"] and not sig["output"]["fault"] and not sig["output"]["restart"]
    assert sig["rejected"]==sig["after"] and sig["after"]["crc_ok"] and sig["after"]["fault"]
    times={k.decode():int(v) for k,v in re.findall(rb"stage=(\w+).*?elapsed_ms=(\d+)",data("progress","txt"))}
    elapsed=times["DISPLAY_STOPPED"]-times["DISPLAY_NEXT"]
    assert elapsed==1200 and times["MENU_PREPARED"]>times["STOP_DONE"]
    rtl=(root/"rtl05/run.log").read_text(errors="replace")
    assert "Fatal:" not in rtl and rtl.count("# D0 "+sig["after"]["raw"])==2
    runs=re.findall(r"# PASS1273 old=(\d+) mode=(\d+) ack=(\d+) starts=(\d+)",rtl)
    assert [tuple(map(int,x)) for x in runs]==[(1,0,1,2),(1,1,0,2),(0,0,1,2),(0,1,1,2),(0,2,1,2),
                                               (0,3,0,1),(0,4,0,1),(0,5,1,2),(0,6,1,2)]
    from test_nes_admit1273 import bench as replay
    for name,src in [("old",root.parent/"nes-window1271"),("new",root)]:
        assert replay(src/"fit01/inputs")== (root/f"rtl05/{name}.sv").read_text()
    cpu_tests={}
    for count in (0,1):
        for bad in range(2+count):
            tag=f"map-{count}-{bad}"
            lines=(root/(tag+".txt")).read_text().splitlines()
            last=lines[-1].split()
            assert last[2]==("abort" if bad else "ack")
            if not bad:
                assert int(last[1]) in (225,226)
                assert any(" branch " in line for line in lines)
            cpu_tests[tag]=lines[-1]
    fit=root/"fit01"
    def files(d):
        return {p.relative_to(d).as_posix():p.read_bytes() for p in d.rglob("*") if p.is_file()}
    new=files(fit/"inputs")
    with tempfile.TemporaryDirectory() as tmp:
        stage(Path(tmp)/"src")
        assert new==files(Path(tmp)/"src")
    reference=root.parent/"nes-window1271/fit01/inputs"
    old=files(reference)
    assert old.keys()==new.keys() and [k for k in new if new[k]!=old[k]]==["nes_live_joint.sv"]
    assert bench(reference)==bench(fit/"inputs")
    image=contents(fit/"inputs")
    assert image[7168+0x1ba:7168+0x1bf]==bytes.fromhex("a9018d6a60")
    cpu=cart(image)
    hw=fit_report(fit,new,cpu,cpu,0)
    del hw["idle_bytes"]
    pin=[]
    live={}
    for mode in ("debug","release"):
        a=json.loads((root/f"obj/live-{mode}.json").read_text())
        assert a["stopped"] and a["packets"]==195 and a["verified"]==(393216 if mode=="debug" else 0)
        live[mode]=a
        candidate=Path(f"obj/{mode}/candidate/image.elf")
        assert (root/candidate).read_bytes()==(root.parent/"nes-window1272"/candidate).read_bytes()
        for n in (210000,630000):
            a=json.loads((root/f"obj/{mode}/pin{n}/arm.json").read_text())
            assert a["offset"]==n and a["warning"]==0 and a["margin"]>=1024
            assert a["packets"]==199 and a["menu_crc32"]=="0xc014b571"
            assert a["menu"][-1]["read"]==a["menu"][-1]["write"]==65536
            pin.append(dict(mode=mode,**{k:a[k] for k in ("offset","packets","margin","menu_crc32")}))
    assert cpu[0x239d:0x23a3]==bytes.fromhex("90f3c9f3b0ef")
    hw["rtl"]["nes_live_joint.sv"]=sha(new["nes_live_joint.sv"])
    return dict(board=hw,run_ms=elapsed,observed1272=sig,live=live,menu=pin,mesen=cpu_tests,rtl_cases=len(runs),
                scope="Questa lease, journal and native status. Generation 3 fence and token preloaded, capture edge injected. Separate Mesen register and ARM SPI models. Cold reset harness unchanged versus 1272, not rerun. No pin-level confirmation or FPS claim.")

def archive(root,bits,mode):
    with zipfile.ZipFile(root.parent/f"nes-window1272/handoff/NES-1272-SMB3-J-{mode}-SD-ROOT.zip") as z:
        data={k:z.read(k) for k in z.namelist() if k.startswith("sd2snes/")}
        assert len(data)==6 and json.loads(z.read("manifest.json"))["files"]=={k:sha(v) for k,v in data.items()}
    k="sd2snes/firmware.stm"
    prior=data[k]
    if mode=="DEBUG":
        fw=firmware(root,"debug",edition=1273)
        check_debug_image(fw,1273,prior)
        assert b"T270" in fw[512:]
        assert b"S272" in fw[512:]
    else:
        assert mode=="RELEASE"
        raw=firmware(root,"release")
        fw=raw[:4]+zlib.crc32(b"RELEASE1273").to_bytes(4,"little")+raw[8:]
    crc=zlib.crc32(fw[512:])
    assert fw[:4]==b"STM3" and len(fw)<=212992 and fw[4:8]!=prior[4:8]
    assert [int.from_bytes(fw[i:i+4],"little") for i in (4,8,12,16)]==[
        zlib.crc32((mode+"1273").encode()),len(fw)-512,crc,crc^0xffffffff]
    data[k]=fw
    assert data["sd2snes/nes-m4b.bi3"]!=bits
    data["sd2snes/nes-m4b.bi3"]=bits
    assert fw[512:]==prior[512:].replace(b"debug1272",b"debug1273").replace(b"DEBUG1272",b"DEBUG1273")
    manifest=dict(mode=mode.lower(),version=1273,diagnostic_only=False,rom_crc32="5a04eed7",stm3_version=fw[4:8][::-1].hex(),
                  files={k:sha(v) for k,v in data.items()})
    data["manifest.json"]=(json.dumps(manifest,indent=2)+"\n").encode()
    data["README-KO.txt"]=f"""NES 1273 {mode} · 슈퍼마리오 3 일본판 표시 대기 중 다음 수집 보호 시험용
기존 SD를 백업하고 전원을 완전히 끈 뒤 한 판본의 sd2snes 폴더만 SD 루트에 덮어씁니다.
DEBUG를 먼저 사용합니다. firmware.stm과 nes-m4b.bi3를 함께 갱신합니다.
파일 CRC32 5a04eed7인 일본판을 선택하고 타이틀과 첫 스테이지, 종료 후 SD 목록이 정상인지 확인합니다.
DEBUG는 60초 제한입니다. 다음 실행 전에 nes-frame-debug1273.bin과 같은 번호의 stop, game-last, progress를 복사합니다.
RELEASE는 시간 제한과 진단 로그가 없습니다. DEBUG에서 타이틀과 스테이지 진입을 확인한 후 시험하세요.
다른 게임은 기존 안정판을 사용하세요. 게임, 세이브, RESTORE는 포함하지 않습니다.
""".encode("utf-8-sig")
    out=root/f"handoff/NES-1273-SMB3-J-{mode}-SD-ROOT.zip"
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
    verified=root/"verified01"
    bits=(verified/"nes-m4b.bi3").read_bytes()
    assert expand(bits)==(verified/"board.rbf").read_bytes()
    assert (verified/"board.sof").read_bytes()==(root/"fit01/output_files/board.sof").read_bytes()
    result["packages"]=[archive(root,bits,m) for m in ("DEBUG","RELEASE")]
    Path("analysis/nes-window1273.json").write_text(json.dumps(result,indent=2)+"\n")
    print([p["sha256"] for p in result["packages"]])
