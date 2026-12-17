# SPDX-License-Identifier: MIT
"""Gate delivery on the actual 1271 deadline signature and separate boot/menu controls."""
from package_nes_launch1266 import firmware,check_debug_image,sha
from first_nes_launch1266 import source
from build_nes_receipt1271 import stage
from report_nes_status1261 import fit_report,cart,contents
from menu_nes_live1264 import expand
from pathlib import Path
import tempfile,sys,zipfile,json,zlib,re

def validate(root,logs):
    def data(name,extension):
        return (logs/f"nes-{name}-debug1271.{extension}").read_bytes()
    game=data("game-last","txt")
    assert b"frames=2 gen=10 stop=1" in game and b"rt=1 rx=0" in game
    assert data("stop","bin")[38:40]==bytes(2)
    frame=data("frame","bin")
    assert len(frame)==7616 and frame[-60:-56]!=b"T270"
    times={k.decode():int(v) for k,v in re.findall(rb"stage=(\w+).*?elapsed_ms=(\d+)",data("progress","txt"))}
    elapsed=times["DISPLAY_STOPPED"]-times["DISPLAY_NEXT"]
    assert elapsed==1350 and times["MENU_PREPARED"]>times["STOP_DONE"]
    def load(case):
        return json.loads((root/(case+".json")).read_text())
    cases={}
    def check(case,gen,rt,rx):
        r=load(case)
        assert (r["gen"],r["rt"],r["rx"])==(gen,rt,rx),case
        cases[case]={k:r[k] for k in ("offset","gen","rt","rx","serial","marker","polls","delay","fault")}
        return r
    for j in (1,2):
        for name in ("obs","ok","ret","repeat"):
            length=10 if name=="obs" else 69 if name=="repeat" else 12
            r=check(name+str(j),length,int(name=="obs"),0)
            assert r["offset"]==210000*(2*j-1) and r["delay"]==-1
            assert r["observers"]==[[i,c] for i in range(88,147 if name=="repeat" else 89) for c in (112,115)]
            if name in ("ok","repeat"):
                m=bytes.fromhex(r["marker"])
                assert m[:4]==b"S272" and m[-1]==2 and int.from_bytes(m[4:8],"little")==8221
    check("normal",12,0,0)
    assert check("empty",12,0,0)["marker"].endswith("01")
    for fault in ("token","fault","crc"):
        assert check(fault+"02",10,4,30)["serial"]==88
    menu=load("menu")
    assert [(a["clear"],a["ready"],a["stale"],a["same"]) for a in menu]==[
        (0,2100000,0,True),(1,2100000,0,True),(0,3300000,25,False),(1,3300000,0,True)]
    fit=root.parent/"nes-window1271/fit01"
    def files(d):
        return {p.relative_to(d).as_posix():p.read_bytes() for p in d.rglob("*") if p.is_file()}
    new=files(fit/"inputs")
    with tempfile.TemporaryDirectory() as tmp:
        stage(Path(tmp)/"src")
        assert new==files(Path(tmp)/"src")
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
        asm=(root/(mode+"-main.asm")).read_text()
        assert re.search(r"<snes_set_snes_cmd>.*?<snes_set_mcu_cmd>.*?<snes_reset>.*?<snes_set_mcu_cmd>.*?<snescmd_writebyte>.*?<snes_get_mcu_cmd>",asm,re.S)
        for n in (210000,630000):
            a=json.loads((root/f"obj/{mode}/pin{n}/arm.json").read_text())
            assert a["offset"]==n and a["warning"]==0 and a["margin"]>=1024
            assert a["packets"]==199 and a["menu_crc32"]=="0xc014b571"
            assert a["menu"][-1]["read"]==a["menu"][-1]["write"]==65536
            pin.append(dict(mode=mode,**{k:a[k] for k in ("offset","packets","margin","menu_crc32")}))
    abort=(root/"power01/abort.log").read_text(errors="replace")
    assert "# PASS1222 abort=7 restart=7" in abort and "# Errors: 0," in abort
    power={}
    for phase in (6,24):
        path=root/f"power01/game-{phase}.log"
        t=path.read_text(errors="replace")
        assert "# Errors: 0," in t and "# PASS1223 game RESET" in t
        power[phase]=next(s for s in t.splitlines() if "PASS1223 game RESET" in s)
        assert list(source(path.with_suffix(".txt")))==list(source(root.parent/"nes-window1266/power05/game-6.txt"))
    return dict(board1271=hw,live=live,menu=pin,mesen=menu,run_ms=elapsed,arm=cases,questa=power,abort_restart=7,
                scope="Same FPGA as 1271. Questa RESET to first capture only. Separate ARM 3 CPI, SPI wire model, observer due at first returned prefix and repeated scripted warm inputs. Mesen menu with scripted stale ready and delayed service. Hardware cause and sustained gameplay not established.")

def archive(root,bits,mode):
    with zipfile.ZipFile(root.parent/f"nes-window1271/handoff/NES-1271-SMB3-J-{mode}-SD-ROOT.zip") as z:
        data={k:z.read(k) for k in z.namelist() if k.startswith("sd2snes/")}
        assert len(data)==6 and json.loads(z.read("manifest.json"))["files"]=={k:sha(v) for k,v in data.items()}
    k="sd2snes/firmware.stm"
    prior=data[k]
    if mode=="DEBUG":
        fw=firmware(root,"debug",edition=1272)
        check_debug_image(fw,1272,prior)
        assert b"T270" in fw[512:]
        assert b"S272" in fw[512:]
    else:
        assert mode=="RELEASE"
        raw=firmware(root,"release")
        fw=raw[:4]+zlib.crc32(b"RELEASE1272").to_bytes(4,"little")+raw[8:]
    crc=zlib.crc32(fw[512:])
    assert fw[:4]==b"STM3" and len(fw)<=212992 and fw[4:8]!=prior[4:8]
    assert [int.from_bytes(fw[i:i+4],"little") for i in (4,8,12,16)]==[
        zlib.crc32((mode+"1272").encode()),len(fw)-512,crc,crc^0xffffffff]
    data[k]=fw
    assert data["sd2snes/nes-m4b.bi3"]==bits and fw[512:]!=prior[512:]
    manifest=dict(mode=mode.lower(),version=1272,diagnostic_only=False,rom_crc32="5a04eed7",stm3_version=fw[4:8][::-1].hex(),
                  files={k:sha(v) for k,v in data.items()})
    data["manifest.json"]=(json.dumps(manifest,indent=2)+"\n").encode()
    data["README-KO.txt"]=f"""NES 1272 {mode} · 슈퍼마리오 3 일본판 스크롤 전송과 SD 메뉴 복귀 시험용
기존 SD를 백업하고 전원을 완전히 끈 뒤 한 판본의 sd2snes 폴더만 SD 루트에 덮어씁니다.
DEBUG를 먼저 사용합니다. firmware.stm과 nes-m4b.bi3를 함께 갱신합니다.
파일 CRC32 5a04eed7인 일본판을 선택하고 타이틀과 첫 스테이지, 종료 후 SD 목록이 정상인지 확인합니다.
DEBUG는 60초 제한입니다. 다음 실행 전에 nes-frame-debug1272.bin과 같은 번호의 stop, game-last, progress를 복사합니다.
RELEASE는 시간 제한과 진단 로그가 없습니다. DEBUG에서 타이틀과 스테이지 진입을 확인한 후 시험하세요.
다른 게임은 기존 안정판을 사용하세요. 게임, 세이브, RESTORE는 포함하지 않습니다.
""".encode("utf-8-sig")
    out=root/f"handoff/NES-1272-SMB3-J-{mode}-SD-ROOT.zip"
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
    verified=root.parent/"nes-window1271/verified01"
    bits=(verified/"nes-m4b.bi3").read_bytes()
    assert expand(bits)==(verified/"board.rbf").read_bytes()
    result["packages"]=[archive(root,bits,m) for m in ("DEBUG","RELEASE")]
    Path("analysis/nes-window1272.json").write_text(json.dumps(result,indent=2)+"\n")
    print([p["sha256"] for p in result["packages"]])
