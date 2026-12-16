# SPDX-License-Identifier: MIT
"""Decode a retained failure and repackage the debug image with unchanged 1266 gateware."""
from package_nes_launch1266 import firmware,sha,Path,sys,json,zipfile,zlib

def status(reply,marker):
    crc=0
    for b in reply[:-1]:
        crc^=b
        for _ in range(8):crc=((crc<<1)^(7 if crc&128 else 0))&255
    d=dict(raw=reply.hex(),marker_ok=reply[0]==marker,crc_ok=reply[-1]==crc)
    if d["marker_ok"] and d["crc_ok"]:
        d.update(flags=reply[1],fault=bool(reply[1]&128))
        if marker==214:d.update(token=int.from_bytes(reply[2:4],"big"),reserved=reply[1]&124)
        else:d["restart"]=(reply[1]>>4)&3
    return d

def decode(b):
    assert len(b)==7616
    p=b[-60:]
    if p[:4]!=b"D067":return None
    word=lambda i:int.from_bytes(p[i:i+2],"little")
    return dict(first=status(p[5:12],214),generation=word(12),next_token=word(14),
                state=p[16],patches=p[17],records=word(18),at=[word(i) for i in range(20,32,2)],
                second=status(p[33:40],214) if p[40]>=1 else None,
                output=status(p[41:60],247) if p[40]==2 else None)

def archive(root):
    assert not sys.flags.optimize
    prev=root.parent/"nes-window1266"
    for case in ("fault","crc"):
        probe=decode(bytes(7556)+(root/(case+".bin")).read_bytes())
        assert probe["first"]==probe["second"] and probe["output"]["restart"]==0
        assert probe["first"]["marker_ok"] and probe["first"]["crc_ok"]==(case=="fault")
        if case=="fault":assert probe["first"]["fault"]
        assert probe["generation"]==2 and probe["next_token"]==32
    for offset in (210000,630000):
        m=json.loads((root/f"obj/debug/pin{offset}/arm.json").read_text())
        assert m["offset"]==offset and m["warning"]==0 and m["margin"]>=1024
        assert m["packets"]==199 and m["menu_crc32"]=="0xc014b571"
        assert m["menu"][-1]["read"]==m["menu"][-1]["write"]==65536
    live=json.loads((root/"obj/live-debug.json").read_text())
    assert live["stopped"] and live["packets"]==195 and live["verified"]==393216
    with zipfile.ZipFile(prev/"handoff/NES-1266-SMB3-J-DEBUG-SD-ROOT.zip") as z:
        data={k:z.read(k) for k in z.namelist() if k.startswith("sd2snes/")}
        assert json.loads(z.read("manifest.json"))["files"]=={k:sha(v) for k,v in data.items()}
    assert data["sd2snes/nes-m4b.bi3"]==(prev/"verified03/nes-m4b.bi3").read_bytes()
    fw=firmware(root,"debug")
    b=fw[512:]
    assert b.count(b"debug1266")==4 and b.count(b"DEBUG1266")==1
    b=b.replace(b"debug1266",b"debug1267").replace(b"DEBUG1266",b"DEBUG1267")
    crc=zlib.crc32(b)
    fw=fw[:12]+crc.to_bytes(4,"little")+(crc^0xffffffff).to_bytes(4,"little")+fw[20:512]+b
    assert len(fw)<=212992 and fw[:4]==b"STM3" and int.from_bytes(fw[8:12],"little")==len(b)
    data["sd2snes/firmware.stm"]=fw
    manifest=dict(mode="debug",version=1267,rom_crc32="5a04eed7",diagnostic_only=True,
                  files={k:sha(v) for k,v in data.items()})
    data["manifest.json"]=(json.dumps(manifest,indent=2)+"\n").encode()
    data["README-KO.txt"]="""1267 슈퍼 마리오 3 일본판 수신 오류 진단 전용
기존 SD를 백업하고 sd2snes 폴더를 SD 루트에 덮어씁니다.
일본판 원본 Super Mario Bros 3 (J).nes (파일 CRC32 5a04eed7)를 선택하세요.
입력 없이 자동 종료나 메뉴 복귀를 기다리세요. 디버그판은 60초 제한이 있습니다.
다음 실행 전에 nes-frame-debug1267.bin과 같은 번호의 stop, game-last, progress 파일을 보관하세요.
1266의 종료 원인을 구별하는 진단판입니다. 게임, 저장 파일, RESTORE는 포함하지 않습니다.
""".encode("utf-8-sig")
    out=root/"handoff/NES-1267-SMB3-J-DEBUG-SD-ROOT.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for name,file in data.items():z.writestr(name,file)
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None and z.namelist()==list(data)
        for name,file in data.items():assert z.read(name)==file
    print(len(fw),sha(out.read_bytes()))

if __name__=="__main__":
    p=Path(sys.argv[1])
    if p.is_dir():archive(p)
    else:print(json.dumps(decode(p.read_bytes()),indent=2))
