# SPDX-License-Identifier: MIT
"""Feed a checked MMC3 map through the existing tile aperture with ROM contention."""
import argparse
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

from measure_nes_sparse1163 import (attempt, encode, spans, FIXTURE_GENERATION, FIXTURE_OFFSET,
                                   PREVIOUS, MAP_BYTES, MASTER_HZ, RELEASE_CLOCKS, EPOCH, BANK)
from trace_nes_tail522 import CLOCKED_INPUT

ROOT = Path(__file__).resolve().parents[1]
HOST_HZ = 84_000_000
BENCH = ROOT / "tests/nes-functional/map_aperture1164_tb.sv"
PRODUCER = ROOT / "src/nes/rtl/nes_map_chunk1164.sv"
MODULES = ("nes_source_tile192", "nes_tile205", "nes_native_arbiter165", "nes_rom_physical",
           "nes_tile_bulk206", "nes_native_mailbox206", "nes_domain_reset124",
           "nes_bulk_aperture188", "nes_bulk_control194", "nes_capture_lease201")


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"expected one instance: {old}")
    return text.replace(old, new, 1)


def share(text):
    text = once(text, " input wire nes_clk,host_clk", """ input wire map_begin,map_put,map_seal,
 input wire [11:0] map_length,input wire [15:0] map_generation,input wire [7:0] map_data,
 output wire map_begin_ready,map_byte_ready,chunk_map,
 input wire nes_clk,host_clk""")
    text = once(text, " wire begin_ready,put_ready,producer_error;", """ wire begin_ready,put_ready,producer_error;
 reg map_claimed;
 reg [1:0] map_tags;
 // The tile writer retains its slot through SEAL. Map ownership can only
 // start between chunks, and the writer cannot change until one owner seals.
 wire map_grant=!hc && (map_claimed || (map_begin && state==CHECK && !opened));
 wire can_begin=token!=32'hffffffff;
 assign map_begin_ready=map_grant && can_begin && begin_ready && !map_claimed;
 assign map_byte_ready=map_grant && map_claimed && put_ready;
 assign chunk_map=chunk_ready && map_tags[reader];""")
    text = once(text, " assign word_ready=!hc&&word_valid", " assign word_ready=!hc&&!map_grant&&word_valid")
    text = once(text, ".begin_valid(state==OPEN&&!hc&&token!=32'hffffffff),.begin_length(12'd2048)",
                ".begin_valid(map_grant ? (map_begin&&can_begin&&!map_claimed) : (state==OPEN&&!hc&&can_begin)),"
                ".begin_length(map_grant ? map_length : 12'd2048)")
    text = once(text, ".byte_valid(state==WRITE&&!hc),.byte_data(read_data)",
                ".byte_valid(map_grant ? (map_put&&map_claimed) : (state==WRITE&&!hc)),"
                ".byte_data(map_grant ? map_data : read_data)")
    text = once(text, ".seal(state==SEAL&&!hc)", ".seal(map_grant ? (map_seal&&map_claimed) : (state==SEAL&&!hc))")
    text = once(text, "host_failed<=0;state<=INIT", "map_claimed<=0;map_tags<=0;host_failed<=0;state<=INIT")
    text = once(text, "     CHECK:if(word_valid)begin", """     CHECK:if(map_grant)begin
      if(map_begin&&!can_begin)host_failed<=1;
      if(map_begin&&map_begin_ready)begin
       map_claimed<=1;
       descriptors[writer]<={map_generation,1'b0,10'd0};
       map_tags[writer]<=1;
      end
      if(map_seal&&map_claimed)begin
       map_claimed<=0;writer<=!writer;token<=token+1'b1;
      end
     end else if(word_valid)begin""")
    return once(text, "           descriptors[writer]<={wgen,wkind,wslot};",
                "           map_tags[writer]<=0;descriptors[writer]<={wgen,wkind,wslot};")


def independent_reference(before, after):
    words = struct.iter_unpack("<H", after)
    groups = []
    for modified, rows in itertools.groupby(
            enumerate(zip(struct.iter_unpack("<H", before), words)),
            key=lambda item: item[1][0] != item[1][1]):
        if modified:
            group = [(address, rhs[0]) for address, (_, rhs) in rows]
            groups.append(group)
    headers = (EPOCH, PREVIOUS, FIXTURE_GENERATION, BANK * 32768 + len(groups))
    tags = [len(group)*1024+group[0][0] for group in groups]
    words = [v for group in groups for _,v in group]
    # Per-generation oracle assembled independently of the gateware scanner.
    return struct.pack("<" + "H" * (len(headers)+len(tags)+len(words)), *headers, *tags, *words)


def run_process(exe, args, folder, log, timeout=90):
    with log.open("wb") as f:
        proc = subprocess.run([str(exe), *map(str, args)], cwd=folder, stdout=f, stderr=subprocess.STDOUT,
                              timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW)
    output = log.read_text(errors="replace")
    if proc.returncode or re.search(r"\*\* (Error|Fatal)", output):
        raise RuntimeError(f"tool failed; see {log}")
    return output


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cold_restore(mesen, client_trace, packets, dirty, output, *, replacement=None):
    output.mkdir()
    client = client_trace / "client.sfc"
    old_script = client_trace / "capture.lua"
    assert sha(client) == "fa6675dec818074dc337201c739540bc58d5a369fba2a2e2085c19b0e1ab652e"
    shutil.copyfile(client, output/"client.sfc")
    assert dirty.stat().st_size == MAP_BYTES
    shutil.copyfile(dirty, output/"dirty-map.bin")
    coverage = {905:set(),906:set()}
    starts, clock = {}, 0
    packet_count = 0
    for generation in coverage:
        for field in ("map", "expected", "colors636"):
            name = f"{field}-{generation}.bin"
            shutil.copyfile(client_trace/name, output/name)
    if replacement is not None:
        assert len(replacement)==2 and all(len(p)==4096 for p in replacement)
        for g,page in zip(coverage,replacement):
            (output/f"map-{g}.bin").write_bytes(page)
    with (output/"arrivals.tsv").open("w",encoding="ascii",newline="\n") as f:
        for line in packets.read_text(encoding="utf-8").splitlines():
            _,at,encoded,tile = json.loads(line)
            request = bytes.fromhex(encoded)
            g = int.from_bytes(request[8:10],"little")
            if g not in coverage:
                break
            if replacement is not None and request[1]==2 and request[0] in (2,4,5):
                first=int.from_bytes(request[10:12],"little")
                width=12 if request[0]==2 else 14
                size=int.from_bytes(request[width:width+2],"little")
                data=replacement[g-905][first:first+size]
                if request[0]!=2:
                    assert request[0]==4 and data==data[:2]*(size//2)
                    data=data[:2]
                assert len(request)==16+len(data)
                encoded=(request[:16]+data).hex()
            starts.setdefault(g,at)
            assert at >= clock
            clock = at
            f.write(f"{at}\t{encoded}\t{tile}\n")
            packet_count += 1
            if request[1] == 2 and request[0] in (2,4,5):
                first = int.from_bytes(request[10:12],"little")
                at_length = 12 if request[0] == 2 else 14
                size = int.from_bytes(request[at_length:at_length+2],"little")
                coverage[g].update(range(first,first+size))
        f.write(f"{clock+1}\tFINISH\t\n")
    assert all(addresses == set(range(4096)) for addresses in coverage.values())
    s = old_script.read_text(encoding="utf-8")
    s, changed = re.subn(r"^local ROOT=.*$", lambda _: "local ROOT="+json.dumps(output.as_posix()), s, flags=re.M)
    assert changed == 1
    startup = """
local damage1164=file("dirty-map.bin")
for bank=0,1 do
 local v=0x6000+bank*0x4000
 local w=0x15000+bank*0x8000
 for i=0,4095 do
  local old=damage1164:byte(1+((i-2048)%#damage1164))
  emu.write(v+i,old,emu.memType.snesVideoRam)
  emu.write(w+i,old,emu.memType.snesWorkRam)
 end
end
"""
    s = once(s, "local reads,token,commits", startup+"local reads,token,commits")
    beginning = s.index("local sequence=0;")
    finish = s.index("checkedMem527(function(a,v)\n if a==0x6000",beginning)
    schedule = "\n".join(f"sourceRelease[{g}]={t}" for g,t in starts.items())
    # Same callback and exact historical E1 arrivals, without the pipe peer.
    s = (s[:beginning]+schedule+
         "\nlocal function unhex(b)return (b:gsub('..',function(c)return string.char(tonumber(c,16))end))end\n"+
         CLOCKED_INPUT+s[finish:])
    s = once(s,"and 53 or (FAULT-905)", "and 2 or (FAULT-905)")
    script = output/"capture.lua"
    script.write_text(s,encoding="utf-8")
    with (output/"mesen.log").open("wb") as log:
        p = subprocess.run([str(mesen),"--testRunner",str(script),str(output/"client.sfc"),
                            "--timeout=30","--doNotSaveSettings","--enableStdout",
                            "--snes.disableFrameSkipping=true","--debug.scriptWindow.allowIoOsAccess=true"],
                           cwd=output,stdout=log,stderr=subprocess.STDOUT,timeout=45,
                           creationflags=subprocess.CREATE_NO_WINDOW,
                           env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
    if p.returncode or (output/"callback-error.txt").exists():
        raise RuntimeError(f"legacy full refresh failed; inspect {output}")
    r = json.loads((output/"result.json").read_bytes())
    assert r["passed"] and r["commits"]==2 and r["last_status"]==1
    return dict(legacy_packets=packet_count, map_coverage={g:len(v) for g,v in coverage.items()},
                generations=[row["generation"] for row in r["frames"]],
                dirty_map_sha256=sha(dirty), legacy_client_sha256=sha(client),
                legacy_lua_sha256=sha(old_script), legacy_trace_sha256=sha(packets),
                vram_dma_bytes=r["vram_DMA_B"], final_status=r["last_status"])


def trial(a):
    if os.environ.get("SALT_LICENSE_SERVER") != "18000@localhost":
        raise RuntimeError("Use the authorized FLOAT wrapper")
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    pins = [a.inputs / f"frame{n}.metadata" for n in (PREVIOUS, FIXTURE_GENERATION)]
    frame = [file.read_bytes()[FIXTURE_OFFSET:FIXTURE_OFFSET+MAP_BYTES] for file in pins]
    oracle = independent_reference(*frame)
    candidate = encode(*frame, spans(*frame, 0), compact=True)
    assert len(candidate) == len(oracle) == 132 and candidate == oracle
    plan = a.inputs / "frame957.plans"
    board_files = [a.board / (module + ".sv") for module in MODULES]
    cases, reports = [], []
    with tempfile.TemporaryDirectory(prefix="nes-link1164-") as directory:
        work = Path(directory)
        for p, name in zip(frame, ("previous.hex", "current.hex")):
            (work / name).write_text("".join(f"{v:04x}\n" for v, in struct.iter_unpack("<H",p)), encoding="ascii")
        for p, name in ((oracle,"expect.hex"),(candidate,"candidate.hex")):
            (work / name).write_text("".join(f"{value:02x}\n" for value in p), encoding="ascii")
        shutil.copyfile(plan, work/"plans.txt")
        for file in [*board_files, BENCH, PRODUCER]:
            shutil.copyfile(file, work/file.name)
        bulk = work/"nes_tile_bulk206.sv"
        bulk.write_text(share(bulk.read_text()), encoding="utf-8")
        shutil.copyfile(bulk, out/"candidate-tile-bulk.sv")
        def sim(program, flags, name):
            return run_process(a.bin/(program+".exe"),flags,work,out/(name+".log"))
        sim("vlib", ["work"], "vlib")
        sim("vlog", ["-sv",*[f.name for f in (*board_files,PRODUCER,BENCH)]], "vlog")
        def replay(offset, stop, wait, key):
            text=sim("vsim",["-c","map_aperture1164_tb",f"-gPHASE_PS={offset}",f"-gSTOP_CASE={stop}",
                             f"-gCHECK_HOST_TICKS={wait}",
                             "-do","onerror {quit -code 1}; run -all; quit -f"],key)
            line=re.search(r"^# RESULT (.*)$",text,re.M)
            assert line and "PASS map_aperture1164" in text
            info={k:int(v) for k,v in (kv.split("=") for kv in line[1].split())}
            data=bytes(int(x,16) for x in (work/"bus.hex").read_text().split())
            assert data == (candidate+oracle)[:16 if stop else 264]
            tiles=bytes(int(x,16) for x in (work/"tile.hex").read_text().split())
            assert len(tiles)==info["tile_bytes"]
            shutil.copyfile(work/"bus.hex",out/(key+".hex"))
            shutil.copyfile(work/"tile.hex",out/(key+"-tile.hex"))
            return info,data,tiles

        for offset, lead in ((0,24),(3500,6)):
            for stop in (0,1):
                key=f"phase{lead}-stop{stop}"
                info,data,tiles=replay(offset,stop,0,key)
                cases.append(dict(lead_lines=lead, phase_ps=offset, **info))
                if not stop:
                    elapsed=math.ceil(info["ready_delay"]*MASTER_HZ/HOST_HZ)
                    for fault in ("normal","reference","stop_upload"):
                        observation=attempt(a.mesen,work,out,frame,"compact_late",0,lead,fault,
                                            physical_dump=data,producer_clocks=elapsed)
                        if fault == "normal":
                            observation["producer_to_checked"] = elapsed + observation["offer_to_checked"]
                            wait=math.ceil(observation["offer_to_checked"]*HOST_HZ/MASTER_HZ)
                            coupled,readback,checked_tiles=replay(offset,0,wait,f"phase{lead}-timed-receipt")
                            assert data==readback and info["ready_delay"]==coupled["ready_delay"] and tiles==checked_tiles
                            returned=math.ceil(coupled["return_delay"]*MASTER_HZ/HOST_HZ)
                            observation["producer_to_collector_return"] = returned
                            observation["collector_margin_clocks"] = RELEASE_CLOCKS-returned
                            observation["timed_receipt"] = coupled
                            assert returned >= observation["producer_to_checked"]
                            tile_ready=math.ceil(coupled["finish_delay"]*MASTER_HZ/HOST_HZ)-elapsed
                            reports.append(attempt(a.mesen,work,out,frame,"compact_late",0,lead,"normal",
                                                   physical_dump=data,producer_clocks=elapsed,
                                                   tile_bytes=tiles,tile_ready_clocks=tile_ready))
                        reports.append(observation)
    cold = {}
    if a.legacy_client_trace is not None:
        for lead in (24,6):
            dirty=out/f"compact_late-gap0-lead{lead}-stop_upload.csv.dirty"
            with tempfile.TemporaryDirectory(prefix="nes-cold1164-") as directory:
                local = Path(directory)/"replay"
                try:
                    cold[lead]=cold_restore(a.mesen,a.legacy_client_trace,a.legacy_packets,dirty,local)
                finally:
                    shutil.copytree(local,out/f"cold{lead}")
    result=dict(scope=__doc__, board=a.board.name,
                provenance={file.name:sha(file) for file in [*pins,plan,*board_files,BENCH,PRODUCER]+
                            [ROOT/"tools/measure_nes_sparse1163.py",Path(__file__)]},
                producer="RTL scans two pinned SNES map snapshots and appends an independent recorded reference",
                ownership="tile and map chunks share one immutable two-slot window; CPU replays its qualified bytes",
                limits=["modeled CPU ROM requests, PSRAM and upstream map snapshots",
                        "sequential RTL/65816 replay with measured receipt time, no physical latch timing or runtime oracle producer",
                        "capture ownership has synthetic start and source snapshots",
                        "legacy full-refresh replay starts at reset with seeded VRAM/WRAM and new cold identities"],
                rtl=cases,cpu=reports,cold_restore=cold)
    (out/"result.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("inputs","board","bin","mesen","out"):
        parser.add_argument("--"+key,type=Path,required=True)
    parser.add_argument("--legacy-client-trace",type=Path)
    parser.add_argument("--legacy-packets",type=Path)
    args=parser.parse_args()
    if bool(args.legacy_client_trace) != bool(args.legacy_packets):
        parser.error("supply both legacy full-refresh inputs together")
    for key in vars(args):
        if getattr(args,key) is not None:
            setattr(args,key,getattr(args,key).resolve())
    trial(args)
