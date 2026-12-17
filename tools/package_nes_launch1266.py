# SPDX-License-Identifier: MIT
"""Only build the two SD test archives after staged reset, recovery and timing."""
from pathlib import Path
from report_nes_launch1266 import check
import sys,hashlib,json,tempfile,subprocess,zipfile,zlib

README="""NES 1266 · 슈퍼 마리오 3 일본판 전용 실기 시험

기존 SD를 백업하고 두 판본을 한 번에 하나씩 사용하세요. ZIP 안 sd2snes 폴더를 SD 루트에 덮어씁니다.
게임과 세이브, RESTORE 파일은 들어 있지 않습니다. 이 시험에서는 일본판 원본 Super Mario Bros 3 (J).nes만 선택하세요.
iNES 파일 CRC32 5a04eed7, 헤더 제외 CRC32 52e2b5e0입니다.
공통 ARM에도 실험 경로가 들어 있습니다. 다른 NES 게임은 기존 안정판으로 시험하세요.

1. 디버그판으로 시작해 소리와 첫 화면, 타이틀 진행, 첫 스테이지 진입을 확인합니다.
2. L+R을 눌러 EXIT TO MENU를 선택하고 SD 목록에서 같은 게임을 다시 선택합니다. 전원을 끄지 않고 첫 화면이 다시 뜨는지 확인합니다.
3. 자동 종료가 되는지도 별도로 확인합니다. 디버그판은 60초 제한이 있습니다.
4. 디버그판의 nes-progress-debug1266.txt, nes-game-last-debug1266.txt, nes-frame-debug1266.bin, nes-stop-debug1266.bin 중 생성된 파일을 다음 실행 전에 보관합니다.
5. 배포판은 시간 제한과 진단 로그가 없습니다. 디버그판에서 재선택까지 확인한 다음 첫 레벨 이동과 메뉴 복귀를 시험합니다.

첫 화면과 저장된 이동 구간의 장치별 재생을 확인한 시험판입니다. 전 구간 연속 플레이와 실기 FPS, 다른 게임, 저장 기능은 이번 판에서 검증하지 않았습니다.
"""

def sha(b):return hashlib.sha256(b).hexdigest()

def check_debug_image(image,edition,previous=None):
    """Check the update identity separately from the application checksum."""
    label=f"DEBUG{edition}".encode("ascii")
    body=image[512:]
    if image[:4]!=b"STM3" or not body or len(image)>212992:
        raise ValueError("invalid STM3 image")
    if previous is not None and image[4:8]==previous[4:8] and body!=previous[512:]:
        raise ValueError("changed payload reuses the installed version")
    crc=zlib.crc32(body)
    words=tuple(int.from_bytes(image[i:i+4],"little") for i in range(4,20,4))
    if words!=(zlib.crc32(label),len(body),crc,crc^0xffffffff):
        raise ValueError("wrong STM3 identity, length or checksum")
    paths=[b"/sd2snes/nes-"+k+b"-"+label.lower()+ext+b"\0" for k,ext in
           ((b"progress",b".txt"),(b"game-last",b".txt"),(b"frame",b".bin"),(b"stop",b".bin"))]
    if any(body.count(p)!=1 for p in paths) or body.count(label+b" seq=")!=1:
        raise ValueError("firmware and diagnostic names disagree")

def firmware(root,mode,*,edition=1266):
    d=root/"obj"/mode/"candidate"
    b=(d/"firmware.stm").read_bytes()
    payload=(d/"image.bin").read_bytes()
    assert b[:4]==b"STM3" and b[512:]==payload and len(b)<=212992
    assert int.from_bytes(b[8:12],"little")==len(payload)
    assert int.from_bytes(b[12:16],"little")==zlib.crc32(payload)
    if mode=="release":
        assert b"debug1160" not in payload
        return b
    # One edition drives both the bootloader version and the diagnostic names.
    label=f"DEBUG{edition}"
    assert len(label)==len("DEBUG1160") and str(edition).isdigit()
    exe=(root.parent/"nes-cart1160/debug/link/src/utils/genhdr.exe").resolve()
    def header(wd,p):
        (wd/"fw.bin").write_bytes(p)
        subprocess.run([exe,"-s","STM3","-h","0x200","-v",label,"-o","hdr.bin","fw.bin"],cwd=wd,check=True)
        return (wd/"hdr.bin").read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        original=header(wd,payload)
        # genhdr defaults bytes 4..7 to a hash of the current time.
        assert original[:4]+original[8:]==b[:4]+b[8:512]
        assert payload.count(b"debug1160")==4 and payload.count(b"DEBUG1160")==1
        marker=label.encode("ascii")
        labels=payload.replace(b"debug1160",marker.lower()).replace(b"DEBUG1160",marker)
        assert labels.replace(marker.lower(),b"debug1160").replace(marker,b"DEBUG1160")==payload
        final=header(wd,labels)
        assert len(final)==512 and final!=b[:512]
        assert int.from_bytes(final[12:16],"little")==zlib.crc32(labels)
        assert int.from_bytes(final[16:20],"little")==0xffffffff^zlib.crc32(labels)
        check_debug_image(final+labels,edition)
        return final+labels

def archives(root,report):
    assert report["ready_for_hardware"]
    out=root/"handoff"
    out.mkdir(exist_ok=True)
    for mode in ("debug","release"):
        name="NES-1266-SMB3-J-"+mode.upper()+"-SD-ROOT.zip"
        with zipfile.ZipFile(root.parent/"nes-cart1160"/("NES-1160-"+mode.upper()+"-SD-ROOT.zip")) as base:
            files={n:base.read(n) for n in base.namelist() if n.startswith("sd2snes/") and not n.startswith("sd2snes/nes-")}
        assert set(files)=={"sd2snes/"+x for x in ("fpga_base.bi3","m3nu.bin","fpga_egbc.bi3","gbc_snes.bin","firmware.stm")}
        assert zlib.crc32(files["sd2snes/m3nu.bin"])==0xc014b571
        files["sd2snes/firmware.stm"]=firmware(root,mode)
        files["sd2snes/nes-m4b.bi3"]=(root/"verified03/nes-m4b.bi3").read_bytes()
        manifest=dict(mode=mode,version=1266,rom_crc32="5a04eed7",
                      files={k:sha(b) for k,b in files.items()})
        files["manifest.json"]=(json.dumps(manifest,indent=2)+"\n").encode()
        files["README-KO.txt"]=README.encode("utf-8-sig")
        with zipfile.ZipFile(out/name,"w",zipfile.ZIP_DEFLATED) as z:
            for key,b in files.items():z.writestr(key,b)
        with zipfile.ZipFile(out/name) as z:
            assert not z.testzip() and z.namelist()==list(files)
            for k,v in files.items():assert z.read(k)==v
        print(name,sha((out/name).read_bytes()))

if __name__=="__main__":
    root=Path(sys.argv[1])
    archives(root,check(root))
