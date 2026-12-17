# SPDX-License-Identifier: MIT
import argparse
import json
import os
import shutil
import struct
import subprocess
import tempfile
from contextlib import nullcontext
from pathlib import Path

from measure_nes_aperture1164 import ROOT
from receiver_nes1185 import image
from replay_nes_board1183 import payload,routine,transfers


def run(args):
    single_phase = getattr(args, "phase", None)
    args.out.mkdir(exist_ok=bool(single_phase))
    probes=ROOT.parent/"probes"
    data=probes/"nes-delta231/test07"
    pages=(probes/"nes-share1184/source02/cold.bin").read_bytes()
    side=probes/"nes-board1183/tiles02"
    tiles=payload(side/"tiles.txt")
    cart_ticks=getattr(args,"cart_ticks",0)
    extra=None
    if cart_ticks:
        from build_nes_cart1186 import list_routine
        extra=list_routine(compact=getattr(args,"compact_list",False))
    row=getattr(args,"row_ticks",False)
    rom,entry=image(args.direct,args.scatter,extra,row_history=row,boot_lead_only=getattr(args,"boot_lead_only",False),reentry_floor=bool(getattr(args,"reentry_clocks",0)))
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
    cold_input_ticks = input_ticks
    cold_returns = getattr(args, "cold_returns", None)
    if cold_returns:
        cold_input_ticks = {r[0]:r[1]+r[-1] for r in (
            list(map(int,line.split())) for line in cold_returns.read_text().splitlines())}
        if cold_input_ticks.keys() != input_ticks.keys():
            raise ValueError("Incomplete full recovery input timing")
    for phase,lead in enumerate((6,24)):
        if single_phase and phase+1 != single_phase:
            continue
        dst=args.out/f"phase{phase+1}"
        if single_phase and dst.exists() and any(dst.iterdir()):
            raise FileExistsError(dst)
        dst.mkdir(exist_ok=bool(single_phase))
        with tempfile.TemporaryDirectory(prefix="lease1185-") as folder:
            wd=Path(folder)
            ready={int(line.split()[0]):int(line.split()[3]) for line in (side/f"ready{lead}.txt").read_text().splitlines()}
            (wd/"reacquire.bin").write_bytes(pages)
            journal=args.scan if args.scan.is_file() else args.scan/f"journal{phase}.txt"
            src=iter(journal.read_text().splitlines())
            old=(data/"frame906.metadata").read_bytes()
            if getattr(args,"bridge",None):
                # All plan bindings have arrived at scanner start. Use that
                # edge as a conservative tile supply fence for the side DMA.
                marks=(args.scan/"record-calendar0.txt").read_text().splitlines()
                ready.update({int(g):(int(t)*12*21477272+999999999)//1000000000
                              for tag,g,t in (m.split() for m in marks if m.startswith("start "))})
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
                            row_times[g]=cycles + (cold_input_ticks.get(g, 0)*84000000 + 21477271)//21477272
                            cycles=0
                        else:assert reads==8192
                        f.write(struct.pack("<HH",cycles,count))
                        for i in range(count):
                            for field in next(src).split():
                                value=int(field,16)
                                f.write(struct.pack("<HB",value>>8,value&255))
                        runs=transfers(g,tiles.get(g,[]),old,new,args.palette)
                        body=routine(runs,reuse_channel=getattr(args,"reuse_channel",False),group_blank=getattr(args,"group_blank",False),**({'visible_budget':True} if getattr(args,'visible_budget',False) else {}))
                        s.write(struct.pack("<IHH",ready.get(g,0)+input_ticks.get(g,0),len(body),len(runs))+body)
                        for kind,addr,buf in runs:s.write(struct.pack("<BHH",kind,addr,len(buf))+buf)
                        s.write(new[4096:5152]);old=new
                    # Cold retransmission reads a fresh immutable capture in each
                    # direction. Archived metadata above is used only as an oracle.
                    descending=bytes(raw[k] for k in range(4095,-1,-1))
                    f.write(raw);f.write(descending[::-1])
            assert next(src,None) is None
            tb=ROOT/"tests/nes-functional"
            overlap = getattr(args, "arm_input", None)
            oracle = bool(overlap)
            if overlap:
                from replay_nes_overlap1192 import write_schedule
                write_schedule(wd,args.input_returns,journal,args.overlap,args.admission,args.fixed_captures,
                               args.pair_dir,getattr(args,"capture_profile",None),getattr(args,"fixed_floor",False),
                               ready if getattr(args,"bridge",None) else None)
                shutil.copy(tb/"input_calendar1192.lua",wd/"input_calendar.lua")
            shutil.copy(tb/"map_side1183.lua",wd/"side.lua")
            shutil.copy(tb/"map_readback1182.lua",wd/"verify.lua")
            trace=getattr(args,"dma_trace",False)
            if trace:
                shutil.copyfile(tb/"dma_timeline1191.lua",wd/"dma.lua")
            (wd/"test.lua").write_text(("local ROW_TICKS={"+",".join(f"[{g}]={v}" for g,v in row_times.items())+"}\n" if row else "")+f"local REENTRY_CLOCKS={getattr(args,'reentry_clocks',0)}\nlocal POLL_TRACE={str(getattr(args,'poll_trace',False)).lower()}\nlocal INPUT_CALENDAR={str(bool(overlap)).lower()}\nlocal DMA_TRACE={str(trace).lower()}\nlocal CART_TICKS={cart_ticks}\nlocal DIRECT={str(args.direct).lower()}\nlocal ENTRY={entry}\nlocal LEAD={lead}\nlocal MODE={json.dumps(args.mode)}\nlocal BASE={json.dumps(wd.as_posix()+'/')}\n"+(tb/"lease1185.lua").read_text(),encoding="utf8")
            (wd/"lease.sfc").write_bytes(rom)
            rpc=nullcontext()
            if oracle:
                from replay_nes_overlap1192 import arm_dispatch
                dispatcher = getattr(args, "dispatch", arm_dispatch)
                rpc = dispatcher(wd, dst, args)
            with (dst/"mesen.log").open("wb") as log,rpc:
                result=subprocess.run([args.mesen,"--testRunner",wd/"test.lua",wd/"lease.sfc","--timeout=600" if getattr(args,"bridge",None) else "--timeout=180" if oracle else "--timeout=90",
                    "--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                    "--debug.scriptWindow.allowIoOsAccess=true",*(["--debug.scriptWindow.scriptTimeout=15"] if oracle else [])],cwd=wd,stdout=log,stderr=subprocess.STDOUT,
                    env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"),timeout=630 if getattr(args,"bridge",None) else 210 if oracle else 110)
            for name in ("events","packets","error","board_bus.txt","readback.txt","traffic.txt","sides.txt","dma-events","input-calendar","ready-events","oam-port"):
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
    p.add_argument("--dma-trace",action="store_true")
    p.add_argument("--group-blank",action="store_true")
    p.add_argument("--reuse-channel",action="store_true")
    p.add_argument("--input-returns",type=Path,help="Start at capture seal and include serialized native input before output")
    args=p.parse_args()
    if args.scatter and not args.direct:p.error("--scatter requires --direct")
    run(args)
