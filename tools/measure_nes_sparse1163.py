# SPDX-License-Identifier: MIT
"""Validate and apply a recorded MMC3 map update on the 65816.

The expected bytes are compiled into this diagnostic ROM. An eventual board
would need an independent live producer for these bytes and the retained-bank
identity. Lua supplies the candidate bytes and models the previously checked
bank. The transfer and checks execute on the emulated hardware.
"""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

from measure_nes_dma1162 import Code, FIXTURE_GENERATION, FIXTURE_OFFSET, FRAME_CLOCKS, LEAD_LINES, MASTER_HZ, RELEASE_CLOCKS

PREVIOUS = 955
EPOCH = 37
BANK = 1
MAP_BYTES = 1536
TARGET_WORD = 0x6000 + FIXTURE_OFFSET // 2
WRAM = 0x0800
EXPECTED = 0xA000
HEADER = struct.Struct("<5H")
SPAN = struct.Struct("<3H")
COMPACT_HEADER = struct.Struct("<4H")


def spans(previous, desired, gap):
    result = []
    for index in range(0, MAP_BYTES, 2):
        if previous[index:index + 2] == desired[index:index + 2]:
            continue
        if result and index - result[-1][1] <= gap * 2:
            result[-1][1] = index + 2
        else:
            result.append([index, index + 2])
    return result


def encode(previous, desired, ranges, compact=False):
    if compact:
        header = COMPACT_HEADER.pack(EPOCH, PREVIOUS, FIXTURE_GENERATION, BANK << 15 | len(ranges))
        tags = b"".join(struct.pack("<H", start // 2 | ((end - start) // 2 << 10))
                        for start, end in ranges)
        return header + tags + b"".join(desired[start:end] for start, end in ranges)
    header = HEADER.pack(EPOCH, PREVIOUS, FIXTURE_GENERATION, BANK, len(ranges))
    descriptors, data = bytearray(), bytearray()
    cursor = len(header) + len(ranges) * SPAN.size
    reconstructed = bytearray(previous)
    for start, end in ranges:
        descriptors.extend(SPAN.pack(TARGET_WORD + start // 2, end - start, cursor))
        data.extend(desired[start:end])
        reconstructed[start:end] = desired[start:end]
        cursor += end - start
    assert reconstructed == desired
    return header + descriptors + data


def reference(previous, desired, ranges, compact=False):
    # Separate computation of the expected descriptor and payload stream.
    old = struct.unpack("<768H", previous)
    target = struct.unpack("<768H", desired)
    header = [EPOCH, PREVIOUS, FIXTURE_GENERATION, BANK, len(ranges)]
    desc, words = [], []
    covered = set()
    for left, right in ranges:
        assert 0 <= left < right <= MAP_BYTES and (left | right) & 1 == 0
        block = range(left // 2, right // 2)
        assert not covered.intersection(block)
        if compact:
            assert 1 <= len(block) <= 63
            desc.append(block.start + len(block) * 1024)
        else:
            desc.extend((TARGET_WORD + block.start, right - left,
                         2 * (len(header) + len(ranges) * 3 + len(words))))
        covered.update(block)
        words.extend(target[i] for i in block)
    assert all(old[i] == v or i in covered for i, v in enumerate(target))
    if compact:
        header = [EPOCH, PREVIOUS, FIXTURE_GENERATION, BANK * 32768 + len(ranges)]
    return b"".join(w.to_bytes(2, "little") for w in header + desc + words)


def rom(expected, style, shared_reference=False, tile_chunks=()):
    n = len(expected)
    receive_length = n * (2 if shared_reference else 1)
    compare_address = WRAM + n if shared_reference else EXPECTED
    compact = style.startswith("compact")
    allow_late = style == "compact_late"
    span_count = struct.unpack_from("<H", expected, 6 if compact else 8)[0] & 0x7fff
    c = Code(0x8000)

    def imm(op, value):
        c.emit(op)
        c.word(value)

    def mem(op, address):
        c.absolute(op, address)

    def require_equal(label):
        c.branch(0xf0, label)
        c.jump("reject")
        c.label(label)

    def ready(label):
        mem(0xad, 0x6040)
        c.emit(0xc9, 1)
        require_equal(label)

    def wait_vblank(label, check=False):
        for suffix, op in (("_active", 0x30), ("_blank", 0x10)):
            here = label + suffix
            c.label(here)
            if check:
                ready(here + "_ok")
            mem(0xad, 0x4212)
            c.branch(op, here)

    def line_limit(limit, on_late):
        mem(0xad, 0x213f)  # Reset the OPVCT low/high flip-flop.
        mem(0xad, 0x2137)  # Latch H/V before reading the two bytes.
        mem(0xad, 0x213d)
        c.emit(0xaa)
        mem(0xad, 0x213d)
        c.emit(0x29, 1)  # The ninth bit is the only defined bit in the second byte.
        c.branch(0xd0, on_late)
        c.emit(0x8a, 0xc9, limit+1)
        c.branch(0xb0, on_late)

    c.emit(0x78, 0x18, 0xfb, 0xc2, 0x30)
    imm(0xa2, 0x1fff)
    c.emit(0x9a)
    imm(0xa9, 0)
    c.emit(0x5b, 0xe2, 0x20)
    for address, value in ((0x4200, 0), (0x4201, 0x80), (0x420c, 0), (0x2100, 0x0f),
                           (0x2115, 0x80), (0x2107, 0x40)):
        c.store(address, value)
    wait_vblank("reference")
    c.label("reference")
    c.emit(0xea)
    c.label("wait_offer")
    mem(0xad, 0x6040)
    c.branch(0xf0, "wait_offer")
    c.emit(0xc9, 1)
    require_equal("offer_good")

    c.emit(0xc2, 0x20)
    for label, address, value in (("length", 0x6044, receive_length), ("base_generation", 0x10, PREVIOUS),
                                  ("base_epoch", 0x12, EPOCH), ("base_bank", 0x14, BANK)):
        mem(0xad, address)
        imm(0xc9, value)
        require_equal(label + "_good")
    c.emit(0xe2, 0x20)
    for a, v in ((0x2181, 0), (0x2182, WRAM >> 8), (0x2183, 0),
                 (0x4300, 0), (0x4301, 0x80), (0x4302, 0), (0x4303, 8), (0x4304, 0x40),
                 (0x4305, receive_length & 255), (0x4306, receive_length >> 8), (0x420b, 1)):
        c.store(a, v)
    c.emit(0xea)
    c.label("verify")
    if compact:
        # Fixed-size diagnostic. The contents and destinations are still read
        # from the received stream. Keep error branches local to each group.
        for start in range(0, n, 20):
            c.emit(0xc2, 0x20)
            bad, good = f"group_bad_{start}", f"group_good_{start}"
            for offset in range(start, min(start+20, n), 2):
                mem(0xad, WRAM+offset)
                mem(0xcd, compare_address+offset)
                c.branch(0xd0, bad)
            c.branch(0x80, good)
            c.label(bad)
            c.jump("reject")
            c.label(good)
            c.emit(0xe2, 0x20)
            ready(f"group_live_{start}")
        c.emit(0xc2, 0x20)
    else:
        c.emit(0xc2, 0x20)
        imm(0xa2, n - 2)
        c.label("word_check")
        mem(0xbd, WRAM)
        mem(0xdd, compare_address)
        require_equal("word_good")
        c.emit(0xca, 0xca)
        c.branch(0x30, "checked")
        # Check STOP at most every 16 words while comparing the received copy.
        c.emit(0x8a)
        imm(0x29, 31)
        c.branch(0xd0, "word_check")
        c.emit(0xe2, 0x20)
        ready("verify_still_live")
        c.emit(0xc2, 0x20)
        c.jump("word_check")
    c.label("checked")
    c.emit(0xe2, 0x20)
    ready("copy_still_live")
    c.store(0x6041, 1)

    if allow_late:
        mem(0xad, 0x4212)
        c.branch(0x10, "publication_active")
        c.emit(0xe2, 0x10)
        line_limit(229, "wait_next")
        c.emit(0xc2, 0x10)
        c.branch(0x80, "upload")
        c.label("wait_next")
        c.emit(0xc2, 0x10)
    wait_vblank("publication", check=True)
    c.label("upload")
    c.emit(0xc2, 0x20)
    mem(0x9c, 0x10)  # A partially updated destination cannot serve as a retained base.
    if style != "cpu":
        imm(0xa9, 0x1801)
        mem(0x8d, 0x4300)
        c.emit(0xe2, 0x20)
        c.store(0x4304, 0x7e)
        c.emit(0xc2, 0x20)
    if compact:
        imm(0xa9, WRAM + COMPACT_HEADER.size + span_count * 2)
        mem(0x8d, 0x18)
    imm(0xa2, 0)
    c.label("span")
    c.emit(0xe2, 0x20)
    ready("span_still_live")
    c.emit(0xc2, 0x20)
    if compact:
        mem(0xbd, WRAM + COMPACT_HEADER.size)
        c.emit(0x48)
        imm(0x29, 1023)
        c.emit(0x18)
        imm(0x69, TARGET_WORD)
        mem(0x8d, 0x2116)
        c.emit(0x68, 0xeb, 0x4a)
        imm(0x29, 0x7e)
        mem(0x8d, 0x4305)
        c.emit(0xa8)
        mem(0xad, 0x18)
        mem(0x8d, 0x4302)
        c.emit(0x98, 0x18)
        mem(0x6d, 0x18)
        mem(0x8d, 0x18)
        c.emit(0xe2, 0x20)
        c.store(0x420b, 1)
        c.emit(0xc2, 0x20, 0xe8, 0xe8)
        imm(0xe0, span_count * 2)
    elif style == "dma":
        mem(0xbd, WRAM + HEADER.size)
        mem(0x8d, 0x2116)
        mem(0xbd, WRAM + HEADER.size + 2)
        mem(0x8d, 0x4305)
        mem(0xbd, WRAM + HEADER.size + 4)
        c.emit(0x18)
        imm(0x69, WRAM)
        mem(0x8d, 0x4302)
        c.emit(0xe2, 0x20)
        c.store(0x420b, 1)
        c.emit(0xc2, 0x20)
    else:
        mem(0xbd, WRAM + HEADER.size)
        mem(0x8d, 0x2116)
        mem(0xbd, WRAM + HEADER.size + 2)
        c.emit(0xa8)  # Y is the remaining byte count.
        c.emit(0xda)  # Preserve the descriptor index.
        mem(0xbd, WRAM + HEADER.size + 4)
        c.emit(0xaa)
        c.label("write_word")
        mem(0xbd, WRAM)
        mem(0x8d, 0x2118)
        c.emit(0xe8, 0xe8, 0x88, 0x88)
        c.branch(0xd0, "write_word")
        c.emit(0xfa)
    if not compact:
        c.emit(0x8a, 0x18)
        imm(0x69, SPAN.size)
        c.emit(0xaa)
        imm(0xe0, span_count * SPAN.size)
    c.branch(0xd0, "span")
    c.emit(0xe2, 0x20)
    ready("publish_still_live")
    if tile_chunks:
        c.label("tiles")
        mem(0xad, 0x6046)
        c.emit(0xc9, 1)
        require_equal("tiles_staged")
        # A timed diagnostic of the real tile payload returned by the FPGA.
        # Destination words are in unused VRAM in this test ROM.
        for source, target, size in tile_chunks:
            c.emit(0xc2, 0x20)
            for address, value in ((0x2116,target),(0x4302,source),(0x4305,size)):
                imm(0xa9,value)
                mem(0x8d,address)
            c.emit(0xe2, 0x20)
            c.store(0x420b,1)
    if allow_late:
        mem(0xad, 0x4212)
        c.branch(0x10, "publish_late")
        c.emit(0xe2, 0x10)
        line_limit(246, "publish_late")
        c.emit(0xc2, 0x10)
    c.store(0x2107, 0x60)
    c.emit(0xc2, 0x20)
    imm(0xa9, FIXTURE_GENERATION)
    mem(0x8d, 0x10)
    c.emit(0xe2, 0x20)
    c.store(0x6042, 1)
    c.jump("done")
    if allow_late:
        c.label("publish_late")
        c.jump("reject")
    c.label("reject")
    c.emit(0xc2, 0x20)
    mem(0x9c, 0x10)
    c.emit(0xe2, 0x20)
    c.store(0x6042, 0)
    c.label("done")
    c.branch(0x80, "done")

    program = c.finish()
    assert len(program) < 0x2000 and n <= 2048
    image = bytearray([255]) * 32768
    image[:len(program)] = program
    if not shared_reference:
        image[0x2000:0x2000 + n] = expected
    image[0x7fc0:0x7fd5] = b"NES1163 MAP TEST".ljust(21)
    image[0x7fd5:0x7fdc] = bytes((0x20, 0, 5, 0, 1, 0, 0))
    for offset in range(0x7fe0, 0x8000, 2):
        struct.pack_into("<H", image, offset, 0x8000)
    return image, c.labels, len(program)


LUA = r"""
local function decode(hex)
    local out={}
    for i=1,#hex,2 do out[#out+1]=tonumber(hex:sub(i,i+1),16) end
    return out
end
local packet, old, desired = decode(PACKET), decode(OLD), decode(NEW)
local ref, offer, checked, shown, verify, elapsed = nil,nil,nil,nil,nil,nil
local readCount, opened, dmas, stopped = 0, 0, {}, false
local firstSpan, lastSpan, lineShown, lineFirst = nil,nil,nil,nil
local tiles, staged = decode(TILE_BYTES), false
local target=0xc000+DEST
local front=0x8000+DEST
local function now() return emu.getState().masterClock end
local function vram(addr) return emu.read(addr,emu.memType.snesVideoRam) end
local function setWord(addr,v)
    emu.write(addr,v&255,emu.memType.snesWorkRam)
    emu.write(addr+1,v>>8,emu.memType.snesWorkRam)
end
emu.addMemoryCallback(function()
    ref=now()
    for i=1,#old do
        emu.write(target+i-1,old[i],emu.memType.snesVideoRam)
        emu.write(front+i-1,0x39,emu.memType.snesVideoRam)
    end
    setWord(0x10,FAULT=="base" and PREVIOUS-1 or PREVIOUS)
    setWord(0x12,EPOCH)
    setWord(0x14,BANK)
end,emu.callbackType.exec,LABELS.reference)
emu.addMemoryCallback(function()
    if not ref or now()<ref+PERIOD-LEAD then return 0 end
    if not offer then offer=now() end
    if (FAULT=="stop_check" and verify and now()-verify>=512) or
       (FAULT=="stop_upload" and opened>=1) then stopped=true;return 0 end
    return 1
end,emu.callbackType.read,0x6040)
emu.addMemoryCallback(function(a)
    local length=#packet-(FAULT=="partial" and 2 or 0)
    return a==0x6044 and length&255 or length>>8
end,emu.callbackType.read,0x6044,0x6045)
emu.addMemoryCallback(function()
    if now() < ref+PERIOD-LEAD+TILE_READY then return 0 end
    if not staged then
        for i=1,#tiles do emu.write(0x1000+i-1,tiles[i],emu.memType.snesWorkRam) end
        staged=true
    end
    return 1
end,emu.callbackType.read,0x6046)
emu.addMemoryCallback(function(a)
    assert(a==0x400800+readCount and readCount<#packet,"aperture order")
    readCount=readCount+1
    return packet[readCount]
end,emu.callbackType.read,0x400800,0x400fff)
emu.addMemoryCallback(function() verify=now() end,emu.callbackType.exec,LABELS.verify)
emu.addMemoryCallback(function() checked=now() end,emu.callbackType.write,0x6041)
emu.addMemoryCallback(function()
    opened=opened+1
    if not firstSpan then
        firstSpan=now()
        lineFirst=emu.getState()["ppu.scanline"]
    end
    lastSpan=now()
end,emu.callbackType.write,0x2116)
emu.addMemoryCallback(function() dmas[#dmas+1]=now() end,emu.callbackType.write,0x420b)
emu.addMemoryCallback(function(_,v)
    if v==0x60 then
        shown=now()
        lineShown=emu.getState()["ppu.scanline"]
        assert(lineShown>=225 and lineShown<=246,"publication outside deadline")
    end
end,emu.callbackType.write,0x2107)
emu.addMemoryCallback(function(_,v)
    elapsed=now()
    local complete=(FAULT=="normal")
    local good=complete and (#tiles==0 or shown~=nil)
    assert(v==(good and 1 or 0) and (shown~=nil)==good,"incorrect visibility or success ACK")
    assert(readCount==((FAULT=="base" or FAULT=="partial") and 0 or #packet),"unexpected source reads")
    if complete then
        assert(checked and opened==SPANS+#TILE_CHUNKS and (not shown or shown>lastSpan),
               string.format("range count=%d expected=%d checked=%s time=%d published=%s tile_ready=%s",
                opened,SPANS+#TILE_CHUNKS,tostring(checked),elapsed,tostring(shown),tostring(staged)))
        assert(#dmas==1+(MODE~="cpu" and SPANS or 0)+#TILE_CHUNKS,"DMA count")
        local at=1
        for _,chunk in ipairs(TILE_CHUNKS) do
            for i=0,chunk[2]-1 do
                assert(vram(chunk[1]*2+i)==tiles[at],"wrong tile VRAM")
                at=at+1
            end
        end
        assert(at==#tiles+1,"tile coverage")
    elseif FAULT=="stop_upload" then
        assert(stopped and checked and opened==1,"missing partial update")
    else
        assert(not checked and opened==0,"rejected packet reached VRAM")
        if FAULT=="stop_check" then assert(stopped,"STOP never hit independent check") end
    end
    local kept=emu.read(0x10,emu.memType.snesWorkRam) | (emu.read(0x11,emu.memType.snesWorkRam)<<8)
    assert(kept==(good and GENERATION or 0),"history did not match result")
    for i=1,#old do
        local expected=(complete or (FAULT=="stop_upload" and i>FIRST and i<=LAST)) and desired[i] or old[i]
        assert(vram(target+i-1)==expected,"wrong target byte "..i)
        assert(vram(front+i-1)==0x39,"active bank write")
    end
    local function rel(t) return t and t-ref or -1 end
    local f=assert(io.open(REPORT,"w"))
    f:write("offer,receive_dma,verify,checked,first_span,last_span,show,ack_or_reject,spans,vr_dma,source_reads,first_span_line,publication_line\n")
    local row={rel(offer),rel(dmas[1]),rel(verify),rel(checked),rel(firstSpan),rel(lastSpan),
               rel(shown),rel(elapsed),opened,math.max(0,#dmas-1),readCount,lineFirst or -1,lineShown or -1}
    f:write(table.concat(row,",").."\n")
    f:close()
    if SAVE_DIRTY and FAULT=="stop_upload" then
        local dirty=assert(io.open(REPORT..".dirty","wb"))
        for i=1,#old do dirty:write(string.char(vram(target+i-1))) end
        dirty:close()
    end
    emu.stop(0)
end,emu.callbackType.write,0x6042)
"""


def attempt(mesen, work, output, frame, mode, gap, lead, fault, *,
            physical_dump=None, producer_clocks=0, tile_bytes=b"", tile_ready_clocks=0):
    previous, desired = frame
    ranges = spans(previous, desired, gap)
    compact = mode.startswith("compact")
    payload = encode(previous, desired, ranges, compact)
    expected = reference(previous, desired, ranges, compact)
    assert payload == expected and ranges
    if physical_dump is not None:
        assert physical_dump == payload + expected
    tile_chunks = ((0x1000,0x1000,16),(0x1010,0x1010,48),(0x1040,0x1080,288)) if tile_bytes else ()
    assert sum(chunk[2] for chunk in tile_chunks)==len(tile_bytes)
    image, labels, size = rom(expected, mode, shared_reference=physical_dump is not None, tile_chunks=tile_chunks)
    packet = bytearray(payload if physical_dump is None else physical_dump)
    if fault == "data":
        packet[len(payload)-1] ^= 1
    elif fault == "reference":
        assert physical_dump is not None
        packet[-1] ^= 1
    elif fault == "address":
        packet[COMPACT_HEADER.size if compact else HEADER.size] ^= 1
    elif fault == "overlap":
        begin, stride = (COMPACT_HEADER.size, 2) if compact else (HEADER.size, SPAN.size)
        packet[begin + stride:begin + stride + 2] = packet[begin:begin + 2]
    elif fault == "identity":
        packet[6] ^= 1
    test = f"{mode}-gap{gap}-lead{lead}-{fault}"+("-tiles" if tile_bytes else "")
    (work / "trial.sfc").write_bytes(image)
    result = work / f"{test}.csv"
    constants = dict(PACKET=json.dumps(packet.hex()), OLD=json.dumps(previous.hex()),
                     NEW=json.dumps(desired.hex()), LABELS="{" + ",".join(f"{k}={v}" for k, v in labels.items()) + "}",
                     REPORT=json.dumps(result.as_posix()), PERIOD=FRAME_CLOCKS, DEST=FIXTURE_OFFSET,
                     LEAD=lead*1364-producer_clocks, MODE=json.dumps(mode), FAULT=json.dumps(fault), PREVIOUS=PREVIOUS,
                     EPOCH=EPOCH, BANK=BANK, GENERATION=FIXTURE_GENERATION, SPANS=len(ranges),
                     FIRST=ranges[0][0], LAST=ranges[0][1],
                     SAVE_DIRTY="true" if physical_dump is not None else "false",
                     TILE_BYTES=json.dumps(tile_bytes.hex()), TILE_READY=tile_ready_clocks,
                     TILE_CHUNKS="{"+",".join(f"{{{target},{length}}}" for _,target,length in tile_chunks)+"}")
    script = work / "fixture.lua"
    guard = """
local function checkedMem(f,...)
    return emu.addMemoryCallback(function(...)
        local ok,value=pcall(f,...)
        if ok then return value end
        local log=assert(io.open(REPORT..".error","w"))
        log:write(tostring(value));log:close()
        emu.stop(1)
    end,...)
end
"""
    script.write_text("".join(f"local {k}={v}\n" for k, v in constants.items()) +
                      guard + LUA.replace("emu.addMemoryCallback(", "checkedMem("), encoding="utf-8")
    with (output / f"{test}.log").open("wb") as log:
        process = subprocess.run(
            [str(mesen), "--testRunner", str(script), str(work / "trial.sfc"), "--timeout=10",
             "--doNotSaveSettings", "--enableStdout", "--snes.disableFrameSkipping=true",
             "--debug.scriptWindow.allowIoOsAccess=true"],
            cwd=work, stdout=log, stderr=subprocess.STDOUT, timeout=20,
            creationflags=subprocess.CREATE_NO_WINDOW,
            env=dict(os.environ, DOTNET_ROOT="C:/works/dotnet", DOTNET_ROOT_X64="C:/works/dotnet"))
    if process.returncode or not result.exists():
        (output / f"{test}.lua").write_bytes(script.read_bytes())
        error = Path(str(result)+".error")
        if error.exists():
            (output / error.name).write_bytes(error.read_bytes())
        raise RuntimeError(f"{test}: missing result or emulator error; see log")
    raw = result.read_text(encoding="ascii")
    (output / result.name).write_text(raw, encoding="ascii")
    if physical_dump is not None and fault == "stop_upload":
        dirty = result.with_suffix(result.suffix + ".dirty")
        (output / dirty.name).write_bytes(dirty.read_bytes())
    observed = {key: int(value) for key, value in next(csv.DictReader(io.StringIO(raw))).items()}
    if fault == "normal" and observed["show"] >= 0:
        assert observed["offer"] <= observed["receive_dma"] < observed["verify"] < observed["checked"]
        assert observed["checked"] < observed["first_span"] <= observed["last_span"] < observed["show"]
        index, position = divmod(observed["show"], FRAME_CLOCKS)
        assert position < 22*1364 and 225 <= observed["publication_line"] <= 246, observed
        observed.update(offer_to_checked=observed["checked"] - observed["offer"],
                        publication_period=index, approximate_line=225+position//1364,
                        ack_after_show=observed["ack_or_reject"] - observed["show"])
    return dict(style=mode, gap_words=gap, lead_lines=lead, fault=fault, producer_clocks=producer_clocks,
                companion_tile_bytes=len(tile_bytes), tile_ready_clocks=tile_ready_clocks,
                ranges=len(ranges), packet_bytes=len(packet), payload_bytes=sum(b-a for a,b in ranges),
                program_bytes=size, expected_bytes=len(expected), **observed)


def main(args):
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    inputs = [args.inputs / f"frame{g}.metadata" for g in (PREVIOUS, FIXTURE_GENERATION)]
    raw = [path.read_bytes() for path in inputs]
    assert all(len(item)==8570 for item in raw)
    frame = [item[FIXTURE_OFFSET:FIXTURE_OFFSET+MAP_BYTES] for item in raw]
    assert len(spans(*frame, 0)) == 24
    results = []
    with tempfile.TemporaryDirectory(prefix="nes-sparse1163-") as directory:
        work = Path(directory)
        for lead in LEAD_LINES:
            for style, gap in (("dma", 0), ("cpu", 0), ("dma", 32), ("compact", 0), ("compact_late", 0)):
                results.append(attempt(args.mesen, work, output, frame, style, gap, lead, "normal"))
        for lead, accepted in ((3, 1), (2, 2), (1, 2)):
            row = attempt(args.mesen, work, output, frame, "compact_late", 0, lead, "normal")
            assert row["publication_period"] == accepted, row
            results.append(row)
        for style in ("dma", "compact_late"):
            for fault in ("base", "identity", "partial", "address", "data", "overlap", "stop_check", "stop_upload"):
                results.append(attempt(args.mesen, work, output, frame, style, 0, 6, fault))
    guarded = [row for row in results if row["style"] == "compact_late"
               and row["fault"] == "normal" and row["lead_lines"] in LEAD_LINES]
    assert len(guarded) == 2 and all(row["publication_period"] == 1 for row in guarded)
    assert all(row["offer_to_checked"] < RELEASE_CLOCKS for row in guarded)
    summary = dict(source={p.name: hashlib.sha256(b).hexdigest() for p,b in zip(inputs,raw)},
                   code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   scope=__doc__, reference_master_hz=MASTER_HZ, collector_budget_clocks=RELEASE_CLOCKS,
                   fixture=dict(previous=PREVIOUS, generation=FIXTURE_GENERATION, offset=FIXTURE_OFFSET,
                                bytes=MAP_BYTES, bank=BANK, epoch=EPOCH), measurements=results)
    (output / "result.json").write_text(json.dumps(summary, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "out", "mesen"):
        parser.add_argument("--" + name, type=Path, required=True)
    main(parser.parse_args())
