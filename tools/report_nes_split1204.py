# SPDX-License-Identifier: MIT
"""Cross-check split RTL history against live 1201 slots, CHR and PPU metadata."""
import argparse
import hashlib
import json
import struct
from collections import Counter, defaultdict
from pathlib import Path

from check_nes_mailbox1203 import load_pages
from report_nes_lease1185 import digest, rows
from test_nes_split1204 import RTL, TB


def scene(probes, pages, hashes):
    tile_dir = probes/"nes-board1183/tiles02"
    rom = bytes.fromhex((tile_dir/"chr.hex").read_text())
    slot_file = probes/"nes-slot1201/candidate-slots.bin"
    slots = slot_file.read_bytes()
    hashes.update(slots=digest(slot_file), chr=digest(tile_dir/"chr.hex"),
                  tile_plan=digest(tile_dir/"tiles.txt"))
    writes = defaultdict(dict)
    for row in rows(tile_dir/"tiles.txt"):
        gen, kind, index, tag, mask, size, *fields = row
        assert size == (32 if kind == 1 else 16)
        data = bytearray(size)
        for y in range(8):
            if kind != 2 and mask & (1 << y):
                alt = fields[16+y]
                data[2*y] = rom[(tag if alt == 65535 else alt)*16 + fields[2*y]]
                data[2*y+1] = rom[tag*16 + 8 + fields[2*y+1]]
        assert data == bytes(fields[24:])
        key = (int(kind == 1), index)
        assert key not in writes[gen+904]
        # Keep the physical CHR identity, both plane selectors and all
        # alternate row tags, even when two converted tiles look alike.
        writes[gen+904][key] = ((kind,tag,mask,*fields[:24]), bytes(data))

    banks = [{}, {}]
    needed, side = {}, {}
    offset = 0
    metadata = hashlib.sha256()
    for g in range(905, 976):
        ref = banks[g % 2]
        ref.update(writes[g])
        screen = (probes/f"nes-delta231/test07/frame{g}.metadata").read_bytes()
        assert len(screen) == 8570 and screen[:4096] == pages[g]
        metadata.update(screen)
        side[g] = (screen[4096:4608], screen[4608:5152], screen[5152:])
        if g < 907:
            needed[g] = ref.copy()
            continue
        gen, n = struct.unpack_from("<HH", slots, offset)
        assert gen == g
        seq = struct.unpack_from(f"<{n}H", slots, offset+4)
        offset += 4 + 2*n
        assert seq[0] == 2048 and all(s < 1152 for s in seq[1:])
        live = {(int(s >> 10 == 1), s & 1023) for s in seq}
        bg = {(0, w & 1023) for w, in struct.iter_unpack("<H", pages[g])}
        obj = [s-1024 for s in seq if s >> 10 == 1]
        # The retained ring also covers cells outside the view. Require
        # every map reference in addition to this frame's selected slots.
        live |= bg
        assert live <= ref.keys()
        assert obj == list(side[g][1][2:2+4*len(obj):4])
        needed[g] = {key:ref[key] for key in live}
    assert offset == len(slots)
    hashes["metadata"] = metadata.hexdigest()
    return writes, needed, side


def patch(previous, current):
    # Same even-aligned enclosing interval as the side DMA replay.
    diff = [i for i, (a,b) in enumerate(zip(previous, current, strict=True)) if a != b]
    if not diff:
        return 0, b""
    start = diff[0] & ~1
    return start, current[start:(diff[-1]+2)&~1]


def apply(old, span):
    start, value = span
    return old[:start] + value + old[start+len(value):]


def compare(trace, pages, writes, needed, side):
    slots = [{}, {}]
    maps = [bytes(4096), bytes(4096)]
    active = 0
    previous = 904
    total = Counter()
    timings = []
    split = []
    for _, g, bank, cold, count, chunks, ticks in trace:
        assert bank == 1-active and g > previous and cold == (g < 907)
        assert chunks == (count+127)//128
        assert count == (4096 if cold else sum(a != b for a,b in zip(maps[bank],pages[g])))
        maps[bank] = pages[g]
        if cold:
            slots[bank] = needed[g].copy()
        else:
            assert chunks <= 2
            timings.append(ticks)
            total["skipped"] += g-previous-1
            total["map_bytes"] += count
            total["pages"] += 1
            total["bank_parity_differs"] += (g & 1) != bank
            if chunks == 2:
                split.append(g)
            # Apply the old plan to the correct pre-page history, without
            # propagating errors from earlier hypothetical skipped frames.
            naive = slots[bank] | writes[g]
            missed = {k for k,v in needed[g].items() if k not in naive or naive[k][1] != v[1]}
            total["stale_identity_pages"] += any(naive.get(k) != v for k,v in needed[g].items())
            total["stale_tile_pages"] += bool(missed)
            total["stale_on_split"] += bool(missed) and chunks == 2
            total["missed_bg"] += sum(k == 0 for k,_ in missed)
            total["missed_obj"] += sum(k == 1 for k,_ in missed)
            total["original_tile_bytes"] += sum(len(v[1]) for v in writes[g].values())
            repairs = {k:v for k,v in needed[g].items() if k == (0,0) or slots[bank].get(k) != v}
            total["rebound_tile_bytes"] += sum(len(v[1]) for v in repairs.values())
            slots[bank].update(repairs)
            assert all(slots[bank][k] == data for k,data in needed[g].items())
            for i,label in enumerate(("palette","oam","hdma_raw")):
                before, goal = side[previous][i], side[g][i]
                stale = apply(before,patch(side[g-1][i],goal)) != goal
                total["stale_"+label+"_pages"] += stale
                span = patch(before,goal)
                assert apply(before,span) == goal
                total[label+"_span_bytes"] += len(span[1])
        previous, active = g, bank
    assert previous == 975 and total["pages"]+total["skipped"] == 69
    return dict(total, split_generations=split, split_pages=len(split),
                map_scan_cycles=[min(timings),max(timings)])


def report(probes, run):
    pages, oracle, hashes = load_pages(probes)
    assert pages == oracle
    inputs = scene(probes, pages, hashes)
    assert "PASS1204" in (run/"vsim.log").read_text(errors="replace")
    trace = rows(run/"results.txt")
    results = {}
    baseline = json.loads((RTL.parents[3]/"analysis/nes-mailbox1203.json").read_bytes())
    for stride in range(1,5):
        selected = [r for r in trace if r[0] == stride]
        result = compare(selected,pages,*inputs)
        ref = baseline["publications_per_poll"][str(stride)]
        assert result["map_bytes"] == ref["split_map_bytes"]
        assert result["split_pages"] == ref["full"]
        if stride == 1:
            assert result["stale_tile_pages"] == result["stale_oam_pages"] == 0
        result["old_map_bytes"] = ref["map_bytes"]
        results[str(stride)] = result
    return dict(stage=1204, sources=hashes, rtl=digest(RTL), bench=digest(TB),
                trace=digest(run/"results.txt"), publications_per_poll=results,
                guards=["early map receipt","0/127/128/129/255 records","duplicate receipt","stale side","cross-bank side","wrong ACK",
                        "256/257 boundary","reverse mismatch","overwrite","STOP between chunks",
                        "STOP at ACK","two full restores then delta"],
                scope="RTL checks map writes and supplied receipt identities. Side bytes and slot residency are independently replayed in software. Precompiled pages, synchronous paired reads, synthetic stalls. No physical DMA, FIT, or frame-rate estimate.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    result = report(args.run.resolve().parent.parent,args.run)
    args.out.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
