# SPDX-License-Identifier: MIT
"""Measure 65816 shared-window DMA and independent WRAM CRC on pinned MMC3 map bytes.

The Lua callback supplies bytes where the board would drive the aperture.
The 65816 DMA, CRC, VBlank polling, VRAM write and acknowledgement are executed.
"""
import argparse
import binascii
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

from build_nes_trace_replay import Code

FRAME_CLOCKS = 357368
MASTER_HZ = 21477272
RELEASE_CLOCKS = 35102
FIXTURE_GENERATION = 957
FIXTURE_OFFSET = 2048
PAYLOAD_SIZES = (64, 384, 1536)
# Relative to the preceding VBlank. Give the CPU about 24 or 6 scanlines
# ahead of the first eligible VBlank. The measured reference has poll jitter.
LEAD_LINES = (24, 6)


def make_rom(payload, checked):
    c = Code(0x8000)
    c.emit(0x78, 0x18, 0xfb, 0xc2, 0x30, 0xa2, 0xff, 0x1f, 0x9a,
           0xa9, 0, 0, 0x5b, 0xe2, 0x20)
    for address, value in ((0x4200, 0), (0x420c, 0), (0x2100, 0x0f),
                           (0x2115, 0x80), (0x2107, 0x40)):
        c.store(address, value)

    def wait_vblank(prefix, check=False):
        for phase, condition in (("active", 0x30), ("blank", 0x10)):
            label = prefix + "_" + phase
            c.label(label)
            if check:
                c.absolute(0xad, 0x6040)
                c.emit(0xc9, 1)
                c.branch(0xf0, prefix + "_poll_" + phase)
                c.jump("cancel")
                c.label(prefix + "_poll_" + phase)
            c.absolute(0xad, 0x4212)
            c.branch(condition, label)

    def dma(source, bank, port, mode):
        address = ((0x4300, mode), (0x4301, port),
                   (0x4302, source & 255), (0x4303, source >> 8), (0x4304, bank),
                   (0x4305, len(payload) & 255), (0x4306, len(payload) >> 8))
        for register, value in address:
            c.store(register, value)
        c.store(0x420b, 1)

    wait_vblank("reference")
    c.label("reference")
    c.emit(0xea)
    c.label("offer")
    c.absolute(0xad, 0x6040)
    c.branch(0xf0, "offer")
    c.emit(0xc9, 1)
    c.branch(0xf0, "accepted")
    c.jump("cancel")
    c.label("accepted")

    if checked:
        for address, value in ((0x2181, 0), (0x2182, 0x08), (0x2183, 0)):
            c.store(address, value)
        c.store(0x0800 + len(payload), 0)  # Last word load reads a padded high byte.
        dma(0x0800, 0x40, 0x80, 0)
        c.emit(0xea)  # Separate the first post-DMA callback from the trigger's execution hook.
        c.label("crc_begin")
        c.emit(0xc2, 0x20, 0xa9, 0xff, 0xff, 0x85, 0x20, 0xa0, 0, 0)
        c.label("crc_byte")
        # index = crc.high ^ WRAM[0x0800 + Y], then (crc << 8) ^ table[index].
        c.emit(0xa5, 0x20, 0xeb, 0x59, 0, 0x08, 0x29, 0xff, 0, 0x0a, 0xaa,
               0xa5, 0x20, 0xeb, 0x29, 0, 0xff)
        c.long(0x5f, 0x00a000)
        c.emit(0x85, 0x20, 0xc8, 0x98, 0x29, 63, 0)
        c.branch(0xd0, "crc_next")
        c.emit(0xe2, 0x20)
        c.absolute(0xad, 0x6040)
        c.emit(0xc9, 1)
        c.branch(0xf0, "crc_continue")
        c.jump("cancel")
        c.label("crc_continue")
        c.emit(0xc2, 0x20)
        c.label("crc_next")
        c.emit(0xc0)
        c.word(len(payload))
        c.branch(0xd0, "crc_byte")
        c.emit(0xa5, 0x20, 0xc9)
        c.word(binascii.crc_hqx(payload, 0xffff))
        c.emit(0xe2, 0x20)
        c.branch(0xf0, "verified")
        c.jump("cancel")
        c.label("verified")
    c.store(0x6041, 1)  # Independently checked copy when using WRAM.
    wait_vblank("publish", check=True)
    c.store(0x2116, (FIXTURE_OFFSET // 2) & 255)
    c.store(0x2117, (0x6000 + FIXTURE_OFFSET // 2) >> 8)
    c.label("upload")
    dma(0x0800, 0x7e if checked else 0x40, 0x18, 1)
    c.store(0x2107, 0x60)
    c.store(0x6042, 1)
    c.label("cancel")
    c.emit(0xe2, 0x20)
    c.store(0x6042, 0)
    c.label("hang")
    c.branch(0x80, "hang")
    program = c.finish()
    image = bytearray([255]) * 32768
    image[:len(program)] = program
    for value in range(256):
        struct.pack_into("<H", image, 0x2000 + 2 * value, binascii.crc_hqx(bytes([value]), 0))
    image[0x7fc0:0x7fd5] = b"NES1162 DMA CRC TEST ".ljust(21)
    image[0x7fd5:0x7fdc] = bytes((0x20, 0, 5, 0, 1, 0, 0))
    for offset in range(0x7fe0, 0x8000, 2):
        struct.pack_into("<H", image, offset, 0x8000)
    assert len(image) == 32768
    return image, c.labels, len(program)


LUA = r"""
local function now() return emu.getState().masterClock end
local reference, offer, crc, copied, publish, finished = nil, nil, nil, nil, nil, nil
local data = {}
for i=1,#PAYLOAD,2 do data[#data+1]=tonumber(PAYLOAD:sub(i,i+1),16) end
local count, clocks, target = 0, {}, 0xc000 + DEST
local first_byte, last_byte = nil, nil
local before = {}
local canceled = false
emu.addMemoryCallback(function()
    reference = now()
    for i=1,#data do before[i]=emu.read(target+i-1,emu.memType.snesVideoRam) end
end,emu.callbackType.exec,LABELS.reference)
emu.addMemoryCallback(function()
    if not reference or now() < reference + PERIOD - LEAD then return 0 end
    if not offer then offer=now() end
    if FAULT == "stale" then return 2 end
    if FAULT == "stop" and crc and now() >= crc + 1500 then
        canceled = true
        return 0
    end
    return 1
end,emu.callbackType.read,0x6040)
if LABELS.crc_begin then
    emu.addMemoryCallback(function() crc=now() end,emu.callbackType.exec,LABELS.crc_begin)
end
emu.addMemoryCallback(function(a)
    assert(a == 0x400800 + count and count < #data, "nonsequential source DMA")
    if not first_byte then first_byte=now() end
    last_byte=now()
    count=count+1
    if FAULT == "corrupt" and count == #data then return data[count] ~ 1 end
    return data[count]
end,emu.callbackType.read,0x400800,0x400fff)
emu.addMemoryCallback(function(_,v)
    assert(v==1)
    clocks[#clocks+1]=now()
end,emu.callbackType.write,0x420b)
emu.addMemoryCallback(function(_,v)
    if v == 0x60 then publish=now() end
end,emu.callbackType.write,0x2107)
emu.addMemoryCallback(function() copied=now() end,emu.callbackType.write,0x6041)
emu.addMemoryCallback(function(_,v)
    finished=now()
    local good=FAULT=="normal"
    assert(v==(good and 1 or 0), "wrong outcome")
    assert((publish~=nil)==good, "early or missing publication")
    assert(count==(FAULT=="stale" and 0 or #data))
    if FAULT=="stop" then assert(canceled,"STOP did not fire") end
    if not good then assert(not copied,"corrupt or canceled data released") end
    for i=1,#data do
        assert(emu.read(target+i-1,emu.memType.snesVideoRam)==(good and data[i] or before[i]),
               "wrong VRAM byte at "..i)
        if good and crc then
            assert(emu.read(0x0800+i-1,emu.memType.snesWorkRam)==data[i],"wrong WRAM byte")
        end
    end
    local f=assert(io.open(RESULT,"w"))
    local function rel(t) return t and t-reference or -1 end
    f:write("offer,dma1,crc_start,copy_ready,dma2,publish,ack_or_reject,read_bytes,first_byte,last_byte\n")
    f:write(string.format("%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",rel(offer),rel(clocks[1]),rel(crc),
                          rel(copied),rel(clocks[2]),rel(publish),rel(finished),count,
                          rel(first_byte),rel(last_byte)))
    f:close()
    emu.stop(0)
end,emu.callbackType.write,0x6042)
"""


def run_case(tmp, output, mesen, payload, lead, checked, fault):
    name = f"{len(payload)}-{lead}-{'checked' if checked else 'direct'}-{fault}"
    rom, labels, size = make_rom(payload, checked)
    (tmp / "trial.sfc").write_bytes(rom)
    result = tmp / (name + ".csv")
    constants = {
        "PAYLOAD": json.dumps(payload.hex()), "PERIOD": str(FRAME_CLOCKS),
        "LEAD": str(lead * 1364), "FAULT": json.dumps(fault),
        "DEST": str(FIXTURE_OFFSET), "RESULT": json.dumps(result.as_posix()),
        "LABELS": "{" + ",".join(f"{k}={v}" for k, v in labels.items()) + "}",
    }
    script = tmp / "fixture.lua"
    script.write_text("".join(f"local {key}={value}\n" for key, value in constants.items()) + LUA,
                      encoding="utf-8")
    (output / (name + ".lua")).write_bytes(script.read_bytes())
    with (output / (name + ".log")).open("wb") as log:
        process = subprocess.run(
            [str(mesen), "--testRunner", str(script), str(tmp / "trial.sfc"),
             "--timeout=10", "--doNotSaveSettings", "--enableStdout",
             "--snes.disableFrameSkipping=true", "--debug.scriptWindow.allowIoOsAccess=true"],
            cwd=tmp, stdout=log, stderr=subprocess.STDOUT, timeout=20,
            creationflags=subprocess.CREATE_NO_WINDOW,
            env=dict(os.environ, DOTNET_ROOT="C:/works/dotnet", DOTNET_ROOT_X64="C:/works/dotnet"))
    if process.returncode or not result.exists():
        raise RuntimeError(f"{name}: CPU trace missing or Mesen failed; see raw log")
    shutil.copyfile(result, output / result.name)
    with result.open() as stream:
        values = {key: int(value) for key, value in next(csv.DictReader(stream)).items()}
    if fault == "normal":
        assert values["offer"] >= FRAME_CLOCKS-lead*1364, values
        assert values["offer"] < values["copy_ready"] < values["publish"] < values["ack_or_reject"]
        if checked:
            assert values["dma1"] < values["first_byte"] <= values["last_byte"] < values["crc_start"], values
            assert values["crc_start"] < values["copy_ready"] < values["dma2"], values
        else:
            assert values["dma2"] == values["crc_start"] == -1
        values["offer_to_copy_ready_clocks"] = values["copy_ready"]-values["offer"]
        period_index, raster_clocks = divmod(values["publish"], FRAME_CLOCKS)
        assert raster_clocks < 21 * 1364, values
        values.update(publication_period=period_index, publication_line_approx=225+raster_clocks//1364)
    return dict(payload_bytes=len(payload), lead_lines=lead, checked=checked, fault=fault,
                program_bytes=size, **values)


def run(inputs, output, mesen):
    output.mkdir(parents=True, exist_ok=False)
    source = inputs / f"frame{FIXTURE_GENERATION}.metadata"
    raw = source.read_bytes()
    assert len(raw)==8570
    previous = inputs / "frame955.metadata"  # Previous target bank in alternating-bank replay.
    old_map = previous.read_bytes()
    assert len(old_map)==8570
    usable = raw[FIXTURE_OFFSET:FIXTURE_OFFSET+max(PAYLOAD_SIZES)]
    changed_words, changed_runs = {}, {}
    for n in PAYLOAD_SIZES:
        changed = [i for i in range(0, n, 2) if
                   usable[i:i+2] != old_map[FIXTURE_OFFSET+i:FIXTURE_OFFSET+i+2]]
        changed_words[n] = len(changed)
        change_set = set(changed)
        changed_runs[n] = sum(i-2 not in change_set for i in changed)
    measurements = []
    with tempfile.TemporaryDirectory(prefix="nes-copy1162-") as directory:
        tmp = Path(directory)
        for n in PAYLOAD_SIZES:
            for lead in LEAD_LINES:
                for checked in (False, True):
                    measurements.append(run_case(tmp, output, mesen, usable[:n], lead, checked, "normal"))
        for fault in ("stale", "corrupt", "stop"):
            measurements.append(run_case(tmp, output, mesen, usable[:384], 24, True, fault))
    result = dict(
        scope="actual Mesen 65816 and PPU DMA on aperture byte fixture; no RTL clock or PSRAM traffic",
        master_hz=MASTER_HZ, assumed_frame_clocks=FRAME_CLOCKS, prior_release_budget_clocks=RELEASE_CLOCKS,
        map_offset=FIXTURE_OFFSET, source_generation=FIXTURE_GENERATION, previous_bank_generation=955,
        input_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (source, previous)},
        changed_words=changed_words, contiguous_changed_word_runs=changed_runs,
        measurements=measurements)
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


def aperture(inputs, output, board, questa_bin):
    if os.environ.get("SALT_LICENSE_SERVER") != "18000@localhost":
        raise RuntimeError("Run the aperture replay through the existing FLOAT wrapper")
    output.mkdir(parents=True, exist_ok=False)
    source = inputs / f"frame{FIXTURE_GENERATION}.metadata"
    payload = source.read_bytes()[FIXTURE_OFFSET:FIXTURE_OFFSET + max(PAYLOAD_SIZES)]
    assert len(payload) == max(PAYLOAD_SIZES)
    bench = Path(__file__).resolve().parents[1] / "tests/nes-functional/bulk_aperture188_tb.sv"
    rtl = [board / f for f in ("nes_bulk_aperture188.sv", "nes_domain_reset124.sv",
                              "nes_sink_bus165.sv")]
    cpu_rom = board / "sink-program.hex"

    def sim(program, args, log_name, work):
        path = output / (log_name + ".log")
        with path.open("wb") as log:
            result = subprocess.run([str(questa_bin / (program + ".exe")), *args],
                                    cwd=work, stdout=log, stderr=subprocess.STDOUT, timeout=60)
        text = path.read_text(errors="replace")
        if result.returncode or re.search(r"\*\* (Error|Fatal):", text):
            raise RuntimeError(f"{log_name}: aperture replay failed; see {path.name}")
        return text

    with tempfile.TemporaryDirectory(prefix="nes-aperture1162-") as folder:
        work = Path(folder)
        for path in (*rtl, cpu_rom):
            shutil.copyfile(path, work / path.name)
        testbench = bench.read_text(encoding="utf-8")
        instance = "nes_bulk_aperture188 dut(.*);"
        assert testbench.count(instance) == 1
        # The deployed module added trace outputs after this guard was written.
        testbench = testbench.replace(
            instance, "nes_bulk_aperture188 dut(.writer903(), .reader903(), .*);")
        decoder = "nes_sink_bus165 old_bus(.clk(clk)"
        assert testbench.count(decoder) == 1
        # Mirror the production status block's two registered address samples.
        testbench = testbench.replace(decoder, """
 reg [23:0] addr_meta=0,addr_sync=0;
 always @(posedge clk)begin
  addr_meta<=reset?24'd0:address;
  addr_sync<=reset?24'd0:addr_meta;
 end
 nes_sink_bus165 old_bus(.sampled_bus({addr_sync,8'd0}),.menu_status(8'd0),.clk(clk)""")
        (work / bench.name).write_text(testbench, encoding="utf-8")
        streams = [str(len(PAYLOAD_SIZES))]
        for n in PAYLOAD_SIZES:
            name = f"map-{n}.hex"
            (work / name).write_text("".join(f"{b:02x}\n" for b in payload[:n]), encoding="ascii")
            streams.append(f"{name} {n} {n * 4096}")
        (work / "streams.txt").write_text("\n".join(streams) + "\n", encoding="ascii")
        sim("vlib", ["work"], "vlib", work)
        sim("vlog", ["-sv", *[path.name for path in rtl], bench.name], "vlog", work)
        cases = []
        for phase in (0, 3.5):
            text = sim("vsim", ["-c", "work.bulk_aperture188_tb", f"-gPHASE={phase}",
                                "-do", "onerror {quit -code 1}; run -all; quit -f"],
                       f"phase-{phase}", work)
            marker = re.search(r"PASS BULK188 checks=(\d+) reads=(\d+) streams=(\d+)", text)
            assert marker, f"missing completion at phase {phase}"
            checks, reads, streams_seen = map(int, marker.groups())
            assert streams_seen == len(PAYLOAD_SIZES) and reads >= sum(PAYLOAD_SIZES)
            cases.append(dict(phase_ns=phase, checks=checks, reads=reads, streams=streams_seen))
    return dict(scope="1160 read window and bus decoder RTL with local producer and scripted read strobes",
                source_sha256={path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                               for path in (*rtl, bench, cpu_rom, source)}, cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("inputs", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--mesen", type=Path)
    mode.add_argument("--board", type=Path)
    parser.add_argument("--questa-bin", type=Path)
    args = parser.parse_args()
    inputs, output = args.inputs.resolve(), args.out.resolve()
    if args.mesen:
        run(inputs, output, args.mesen.resolve())
    elif args.questa_bin:
        result = aperture(inputs, output, args.board.resolve(), args.questa_bin.resolve())
        (output / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    else:
        parser.error("--board requires --questa-bin")
