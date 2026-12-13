# SPDX-License-Identifier: MIT
import argparse
import json
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from measure_nes_aperture1164 import ROOT
from receiver_nes1185 import image
from replay_nes_board1183 import payload,routine,transfers


def run(args):
    args.out.mkdir()
    probes=ROOT.parent/"probes"
    data=probes/"nes-delta231/test07"
    pages=(probes/"nes-share1184/source02/cold.bin").read_bytes()
    side=probes/"nes-board1183/tiles02"
    tiles=payload(side/"tiles.txt")
    cart_ticks=getattr(args,"cart_ticks",0)
    extra=None
    if cart_ticks:
        from build_nes_cart1186 import list_routine
        extra=list_routine()
    row=getattr(args,"row_ticks",False)
    rom,entry=image(args.direct,args.scatter,extra,row_history=row)
    # Use the same measured input front end for candidate and control. Column
    # 1 is owned-to-COMMIT and column 7 is COMMIT-to-output (raw clock ticks).
    input_ticks = {}
    if getattr(args, "input_returns", None):
        for line in args.input_returns.read_text().splitlines():
            gen, lease, _, _, _, _, _, tail = map(int, line.split())
            input_ticks[gen] = lease + tail
        if set(input_ticks) != set(range(905, 976)):
            raise ValueError("Incomplete input timing")
        if not row:
            raise ValueError("Input timing requires per-frame output timing")
    for phase,lead in enumerate((6,24)):
        dst=args.out/f"phase{phase+1}"
        dst.mkdir()
        with tempfile.TemporaryDirectory(prefix="lease1185-") as folder:
            wd=Path(folder)
            ready={int(line.split()[0]):int(line.split()[3]) for line in (side/f"ready{lead}.txt").read_text().splitlines()}
            (wd/"reacquire.bin").write_bytes(pages)
            journal=args.scan if args.scan.is_file() else args.scan/f"journal{phase}.txt"
            src=iter(journal.read_text().splitlines())
            old=(data/"frame906.metadata").read_bytes()
            row_times={}
            with (wd/"frames.bin").open("wb") as f,(wd/"side.bin").open("wb") as s:
                s.write(old[4096:5152])
                for g in range(905,976):
                    raw=pages[(g-905)*4096:(g-904)*4096]
                    new=(data/f"frame{g}.metadata").read_bytes()
                    assert raw==new[:4096]
                    if g>=907:
                        gen,cycles,reads,count=map(int,next(src).split())
                        assert gen==g and count<=128
                        if row:
                            assert reads>0 and cycles>0
                            row_times[g]=cycles + (input_ticks.get(g, 0)*84000000 + 21477271)//21477272
                            cycles=0
                        else:assert reads==8192
                        f.write(struct.pack("<HH",cycles,count))
                        for i in range(count):
                            for field in next(src).split():
                                value=int(field,16)
                                f.write(struct.pack("<HB",value>>8,value&255))
                        runs=transfers(g,tiles.get(g,[]),old,new,args.palette)
                        body=routine(runs)
                        s.write(struct.pack("<IHH",ready.get(g,0)+input_ticks.get(g,0),len(body),len(runs))+body)
                        for kind,addr,buf in runs:s.write(struct.pack("<BHH",kind,addr,len(buf))+buf)
                        s.write(new[4096:5152]);old=new
                    # Cold retransmission reads a fresh immutable capture in each
                    # direction. Archived metadata above is used only as an oracle.
                    descending=bytes(raw[k] for k in range(4095,-1,-1))
                    f.write(raw);f.write(descending[::-1])
            assert next(src,None) is None
            tb=ROOT/"tests/nes-functional"
            shutil.copy(tb/"map_side1183.lua",wd/"side.lua")
            shutil.copy(tb/"map_readback1182.lua",wd/"verify.lua")
            (wd/"test.lua").write_text(("local ROW_TICKS={"+",".join(f"[{g}]={v}" for g,v in row_times.items())+"}\n" if row else "")+f"local CART_TICKS={cart_ticks}\nlocal DIRECT={str(args.direct).lower()}\nlocal ENTRY={entry}\nlocal LEAD={lead}\nlocal MODE={json.dumps(args.mode)}\nlocal BASE={json.dumps(wd.as_posix()+'/')}\n"+(tb/"lease1185.lua").read_text(),encoding="utf8")
            (wd/"lease.sfc").write_bytes(rom)
            with (dst/"mesen.log").open("wb") as log:
                result=subprocess.run([args.mesen,"--testRunner",wd/"test.lua",wd/"lease.sfc","--timeout=90",
                    "--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                    "--debug.scriptWindow.allowIoOsAccess=true"],cwd=wd,stdout=log,stderr=subprocess.STDOUT,
                    env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"),timeout=110)
            for name in ("events","packets","error","board_bus.txt","readback.txt","traffic.txt","sides.txt"):
                if (wd/name).exists():shutil.copy(wd/name,dst/name)
            if (dst/"error").exists():raise ValueError((dst/"error").read_text())
            assert result.returncode==0 and len((dst/"events").read_text().splitlines())==69


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("out","scan","mesen"):p.add_argument("--"+arg,type=Path,required=True)
    p.add_argument("--mode",choices=("ok","stopside","stop","vram","prior","packet","overflow","identity"),default="ok")
    p.add_argument("--scatter",action="store_true")
    p.add_argument("--direct",action="store_true")
    p.add_argument("--cart-ticks",type=int,default=0,help="Measured complete SPI page through scanner release (84 MHz)")
    p.add_argument("--row-ticks",action="store_true",help="Use each row checker RTL release time and verify both cold passes")
    p.add_argument("--palette",action="store_true")
    p.add_argument("--input-returns",type=Path,help="Start at capture seal and include serialized native input before output")
    args=p.parse_args()
    if args.scatter and not args.direct:p.error("--scatter requires --direct")
    run(args)
