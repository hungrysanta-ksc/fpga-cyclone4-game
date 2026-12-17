# SPDX-License-Identifier: MIT
"""Run matched map-only controls, exporting PPU reads for FPGA feedback."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import replay_nes_maps1181 as maps


def run(a):
    a.out.mkdir()
    reports = {}
    for enabled in (False, True):
        scan = a.empty_scan if enabled else a.control_scan
        data = a.out / ("empty.bin" if enabled else "control.bin")
        shapes = maps.vectors(a.inputs, data, json.loads(scan.read_bytes()), enabled)
        image, entry = maps.image(39, enabled, fixed_control=True, board_window=a.board_window and enabled)
        for mode in (("ok", "vram", "stop", "stale", "packet") if enabled else ("ok",)):
            for lead in (6, 24):
                key = f"{'empty' if enabled else 'control'}-{mode}-{lead}"
                dst = a.out / key
                dst.mkdir()
                with tempfile.TemporaryDirectory(prefix="verify1182-") as tmp:
                    wd = Path(tmp)
                    shutil.copyfile(data, wd/"pages.bin")
                    shutil.copyfile(maps.LUA.with_name("map_readback1182.lua"),wd/"verify.lua")
                    (wd/"maps.sfc").write_bytes(image)
                    feedback = "nil"
                    if a.feedback and enabled:
                        results = json.loads(a.feedback.read_bytes())[key]
                        feedback = "{"+",".join(f"[{g}]={status}" for g,status in results.items())+"}"
                    fields = dict(BASE=json.dumps(wd.as_posix()+"/"), ENTRY=entry, LEAD=lead,
                                  FAULTS=str(mode=="packet").lower(), EMPTY=str(enabled).lower(),
                                  BOARD=str(a.board_window and enabled).lower(), MODE=json.dumps(mode), FEEDBACK=feedback)
                    script = "".join(f"local {k}={v}\n" for k,v in fields.items())+maps.LUA.read_text()
                    (wd/"maps.lua").write_text(script, encoding="utf8")
                    cmd = [str(a.mesen),"--testRunner",str(wd/"maps.lua"),str(wd/"maps.sfc"),
                           "--timeout=60","--doNotSaveSettings","--enableStdout",
                           "--snes.disableFrameSkipping=true","--debug.scriptWindow.allowIoOsAccess=true"]
                    with (dst/"mesen.log").open("wb") as log:
                        proc = subprocess.run(cmd, cwd=wd, stdout=log, stderr=subprocess.STDOUT,
                            timeout=85,creationflags=subprocess.CREATE_NO_WINDOW,
                            env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
                    for name in ("events","readback.txt","board_bus.txt","traffic.txt","error"):
                        if (wd/name).exists():
                            shutil.copyfile(wd/name,dst/name)
                    if (dst/"error").exists():
                        raise ValueError(key,(dst/"error").read_text())
                    assert proc.returncode==0,key
                rows = [list(map(int,line.split())) for line in (dst/"events").read_text().splitlines()]
                assert [r[0] for r in rows]==list(range(907,976))
                reports[key]=rows
                print(key, rows[-1],flush=True)
    (a.out/"series.json").write_text(json.dumps(dict(shapes=shapes,rows=reports))+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("out","inputs","mesen","empty-scan","control-scan"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--board-window",action="store_true")
    p.add_argument("--feedback",type=Path)
    run(p.parse_args())
