# SPDX-License-Identifier: MIT
"""Trace the real 1160 65816 ROM at the first packet read after its display ACK."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from nes_cf68_pair_preflight import decode

ROOT = Path(__file__).resolve().parents[1]
PROBES = ROOT.parent / "probes"
MESEN = Path("C:/works/emucap/adapters/mesen2/work/mesen/bin/win-x64/Release/Mesen.exe")


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    names = {"m4-32": "04", "chrrom": "03"}
    bindings = {}
    for name, route_id in names.items():
        route = PROBES / "nes-cart1102" / f"fit-{name}-{route_id}"
        with zipfile.ZipFile(PROBES / "nes-cart1160/NES-1160-RELEASE-SD-ROOT.zip") as package:
            packed = package.read(f"sd2snes/nes-{name}.bi3")
        assert decode(packed) == (route / "board.rbf").read_bytes()
        data = bytes.fromhex((route / "inputs/sink-program.hex").read_text())
        bindings[name] = {"package_member_sha256": hashlib.sha256(packed).hexdigest(),
                          "program_sha256": hashlib.sha256(data).hexdigest()}
    assert len(data) == 7168 and len({v["program_sha256"] for v in bindings.values()}) == 1
    rom = bytearray(b"\xff" * 32768)
    rom[:0x13c0] = data[:0x13c0]
    rom[0x1400:0x1c00] = data[0x1400:]
    rom[-64:] = data[0x13c0:0x1400]
    (out / "consumer.sfc").write_bytes(rom)

    rpc = (PROBES / "nes-output511/replay05/rpc.txt").read_text().splitlines()
    with (out / "packets").open("w") as target:
        for i in range(0,len(rpc),5):
            if rpc[i+1] == "PUSH":
                target.write(rpc[i+2]+"\n"+rpc[i+3]+"\n")
    script = (ROOT / "tests/nes-functional/retail_poll1193.lua").read_text()
    with tempfile.TemporaryDirectory(prefix="retail1193-") as tmp,(out / "mesen.log").open("wb") as log:
        work=Path(tmp)
        for f in ("packets","consumer.sfc"):
            shutil.copyfile(out/f,work/f)
        (work/"test.lua").write_text(f"local BASE={json.dumps(work.as_posix(),ensure_ascii=False)}\nlocal LAST=916\n"+script,encoding="utf-8")
        proc = subprocess.run([MESEN, "--testRunner", work/"test.lua", work/"consumer.sfc",
                               "--timeout=40", "--doNotSaveSettings", "--enableStdout",
                               "--snes.disableFrameSkipping=true","--debug.scriptWindow.allowIoOsAccess=true"],
                              cwd=work, env=dict(os.environ, DOTNET_ROOT="C:/works/dotnet",
                                                DOTNET_ROOT_X64="C:/works/dotnet"),
                              stdout=log, stderr=subprocess.STDOUT, timeout=65)
        for f in ("events","post-ack"):
            shutil.copyfile(work/f,out/f)
    events = (out / "events").read_text().splitlines()
    if proc.returncode or not events[-1].startswith("next_poll "):
        raise RuntimeError(events[-4:])
    events = [s.split() for s in events]
    path = [s.split() for s in (out/"post-ack").read_text().splitlines()]
    checks = []
    dispatch = []
    for previous, current in zip(events[1::2],events[2::2],strict=True):
        assert previous[0]=="final" and current[0]=="next_poll" and previous[3]==current[3]
        code = [s[2] for s in path if s[0]==current[3]]
        if dispatch:
            assert dispatch==code
        else:
            dispatch=code
        assert code[-1]=="7e219c" and int(current[4])==int(current[5])==0
        checks.append({"generation":int(previous[3]),"final_ack_clock":int(previous[1]),
                       "final_ack_line":int(previous[2]),"first_queue_poll_clock":int(current[1]),
                       "first_queue_poll_line":int(current[2]),"ack_to_first_poll_clocks":int(current[1])-int(previous[1]),
                       "beam_latches_between":int(current[4]),"reads_of_replay_aperture":int(current[5])})
    assert [c["generation"] for c in checks]==list(range(905,917))
    report = {"release":1160,"boards":bindings, "boot_poll_clock":int(events[0][1]),
              "frames":checks,"common_dispatch_pcs":dispatch,
              "source":"Twelve displayed frames of replay05 RPC payloads; queue offers continuously; actual 65816, staged cartridge replies.",
              "scope":"Retail polls packet-ready at $6000. Replay polls row scan at $6068/6069; these have different protocols. The packet stream tests dispatch after display, not retail 975 off the cartridge."}
    record=json.dumps(report,indent=2)+"\n"
    (out/"report.json").write_text(record)
    (ROOT/"analysis/nes-retail1193.json").write_bytes(record.encode("utf-8"))
    print(f"PASS 1160 retail ACK to first packet-ready read across {len(checks)} displayed frames")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    run(parser.parse_args().out.resolve())
