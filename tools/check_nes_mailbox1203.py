# SPDX-License-Identifier: MIT
"""Map-only reference for consuming two published pages with delayed display ACK."""
import argparse
import json
from collections import Counter
from pathlib import Path

from report_nes_lease1185 import digest


PAGE = 4096
CAPACITY = 128
ROW = 64


def load_pages(probes):
    # Reconstruct logical maps from RTL records relative to the same physical
    # bank two generations earlier. The full images serve as independent oracles.
    path = probes/"nes-share1184/source02/cold.bin"
    raw = path.read_bytes()
    assert len(raw) == 71*PAGE
    oracle = {905+i:raw[i*PAGE:(i+1)*PAGE] for i in range(71)}
    source = {g:oracle[g] for g in (905,906)}
    journal = probes/"nes-slot1201/rtl/journal0.txt"
    lines = iter(journal.read_text().splitlines())
    for expected in range(907,976):
        g, _, _, count = map(int,next(lines).split())
        assert g == expected and count <= CAPACITY
        page = bytearray(source[g-2])
        seen = set()
        for _ in range(count):
            word, check = (int(v,16) for v in next(lines).split())
            offset = word >> 8
            assert word == check and offset not in seen and offset < PAGE
            page[offset] = word & 255
            seen.add(offset)
        assert page == oracle[g]
        source[g] = bytes(page)
    assert next(lines,None) is None
    return source, oracle, dict(image=digest(path), journal=digest(journal))


class Mailbox:
    """Three row masks. Two slots on input and two alternating VRAM banks."""
    def __init__(self, source):
        self.source = source
        self.latest = self.ack = 906
        self.target = 0
        self.vram = [bytearray(source[905]),bytearray(source[906])]
        self.pending = [0, 0]
        self.newest_rows = 0
        self.valid = [True,True]
        self.inflight = None
        self.serial = 0
        self.publish_changes(906)

    def publish_changes(self, g):
        # Derive dirty rows from the precomputed maps for this experiment.
        # Hardware would need a write tap or a charged equivalent.
        self.newest_rows = 0
        for i in range(0, PAGE, ROW):
            if self.source[g-1][i:i+ROW] != self.source[g][i:i+ROW]:
                self.newest_rows |= 1 << (i // ROW)
        for bank in (0, 1):
            self.pending[bank] |= self.newest_rows

    def publish(self):
        self.latest += 1
        self.publish_changes(self.latest)

    def begin(self):
        assert self.inflight is None and self.latest > self.ack
        g = max(self.latest-1,self.ack+1)
        target = self.target
        page = self.source[g]
        old = self.vram[target]
        # The union may include writes for the newer of the two pages.
        # Select actual bytes from the chosen page, then preserve newer dirt at ACK.
        entries = []
        full = not self.valid[target]
        self.compared = 0
        for row in range(PAGE // ROW):
            if full:
                break
            if not self.pending[target] & (1 << row):
                continue
            for i in range(row * ROW, (row+1) * ROW):
                self.compared += 1
                if page[i] != old[i]:
                    if len(entries) == CAPACITY:
                        full = True
                        break
                    entries.append((i, page[i]))
        self.serial += 1
        self.inflight = (self.serial,g,target)
        return self.inflight, (list(enumerate(page)) if full else entries), full

    def accept(self, token, writes, oracle):
        if token != self.inflight:
            return False
        _,g,target = token
        if self.latest-g >= 2:
            self.inflight = None
            return False
        tentative = self.vram[target].copy()
        for offset,value in writes:
            tentative[offset] = value
        if tentative != oracle[g]:
            self.stop()
            return False
        self.vram[target] = tentative
        self.valid[target] = True
        # At most one newer publication can survive the overwrite check.
        self.pending[target] = self.newest_rows if self.latest > g else 0
        self.ack = g
        self.target ^= 1
        self.inflight = None
        return True

    def stop(self):
        self.inflight = None
        self.valid = [False,False]


def run(source, oracle, stride):
    box = Mailbox(source)
    totals = Counter()
    while box.ack < 975:
        for _ in range(min(stride,975-box.latest)):
            box.publish()
        token, writes, full = box.begin()
        _,g,target = token
        totals["compared_bytes_per_side"] += box.compared
        # Count payload under a hypothetical split at entry capacity.
        # This does not simulate SPI, chunk retirement or a longer lease.
        alternate = box.vram[target].copy()
        count = 0
        for row in range(PAGE // ROW):
            if box.pending[target] & (1 << row):
                for i in range(row * ROW, (row + 1) * ROW):
                    if alternate[i] != source[g][i]:
                        alternate[i] = source[g][i]
                        count += 1
        assert alternate == oracle[g]
        assert full == (count > CAPACITY)
        totals["split_map_bytes"] += count
        totals["split_max_records"] = max(totals["split_max_records"], count)
        totals["split_extra_packets"] += max(0, (count-1)//CAPACITY)
        totals["split_compared_per_side"] += box.pending[target].bit_count() * ROW
        naive = box.vram[target].copy()
        for i,(old,new) in enumerate(zip(source[g-2],source[g])):
            if old!=new:
                naive[i]=new
        totals["naive_wrong_pages"] += naive != oracle[g]
        totals["skipped"] += g-box.ack-1
        assert box.accept(token,writes,oracle)
        totals["published"] += 1
        totals["full"] += full
        totals["map_bytes"] += len(writes)
    assert totals["skipped"]+totals["published"] == 69
    assert box.ack == 975
    assert not (stride == 1 and (totals["naive_wrong_pages"] or totals["full"]))
    return dict(totals)


def guards(source, oracle):
    box = Mailbox(source)
    box.publish()
    token, writes, _ = box.begin()
    box.publish()
    assert not box.accept((token[0],908,0),writes,oracle)
    assert box.accept(token,writes,oracle) and box.ack == 907
    token, writes, _ = box.begin()
    box.publish()
    box.publish()
    assert not box.accept(token,writes,oracle) and box.ack == 907
    token, writes, _ = box.begin()
    assert token[1] == 909
    assert box.accept(token,writes,oracle)
    token, writes, _ = box.begin()
    assert writes
    assert not box.accept(token,writes[:-1],oracle) and box.ack == 909
    retry, writes, full = box.begin()
    assert full and not box.accept(token,writes,oracle)
    box.vram[retry[2]][:16] = bytes(16)
    box.stop()
    assert not box.accept(retry,writes,oracle)
    for gen in (910,911,912):
        if box.latest < gen:
            box.publish()
        t, writes, full = box.begin()
        assert t[1]==gen and full==(gen<912)
        assert box.accept(t,writes,oracle)
    return ["wrong_ack", "one_newer", "overwritten", "partial", "stale_retry",
            "stop_during_write", "two_full_then_delta"]


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probes",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    pages, expected, hashes = load_pages(args.probes)
    result = dict(stage=1203, row_mask_bits=3*(PAGE//ROW), change_limit=CAPACITY,
                  source_sha256=hashes, guards=guards(pages,expected),
                  publications_per_poll={n:run(pages,expected,n) for n in (1,2,3,4)},
                  scope="Map-only software model with full reference images and three bounded dirty masks. Input diff and comparison costs are not hardware measurements. Synthetic poll ratios, no timing, resource, tile or side-data claim.")
    args.out.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
