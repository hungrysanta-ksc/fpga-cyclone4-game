# SPDX-License-Identifier: MIT
"""CS1 CHR-ROM service sensitivity for one linked ARM generation.

Retain only observed grants and their paired response latencies. Repeat the
one-frame calendar on the nominal NTSC period, leaving its unobserved tail
empty. The tile decoder is assumed fed continuously with no output stalls.
There is no CPU, bank, SPI or VBlank feedback in this model.
"""
from binascii import crc_hqx
from bisect import bisect_left
from collections import Counter
from hashlib import sha256
import re
import struct

import scene_fps1427 as scene
from prepare_fps1427 import NEW
from wire_nes_hybrid1275 import crc

PERIOD = 341 * 262 * 4
KHZ = 22_000
# Four 1423 Star Soldier captures, full runs, 20 B E8 transactions only.
# This normalizes time for scale. E8 can overlap tile production and ARM
# work, so neither the duration nor a count should be added to the model.
E8_1423_MS = 61737.9445 / 580922


def ms(ticks):
    return round(ticks / KHZ, 5)


def schedule(root, key):
    log = (root / (key+'-vsim.log')).read_text(errors='replace')
    restored = key=='star1600' and root==NEW/'phase1' and '# PASS SAVE STOP cold LOAD' in log
    assert (restored or '# PASS pin capture' in log) and '# Errors: 0,' in log
    matches = re.findall(r'^# FILL clocks=(\d+) grants=(\d+) replies=(\d+) visible=(\d+)', log, re.M)
    assert len(matches)==1
    clocks, issued, count, visible = map(int, matches[0])
    raw = (root / (key+'-slots.txt')).read_bytes()
    pairs = [tuple(map(int, row.split())) for row in raw.splitlines()]
    assert 340_000 < clocks < PERIOD and 0 < count == len(pairs) <= issued <= count+1
    assert 0 <= visible <= issued
    assert all(0 <= s < e <= s+7 and e <= clocks for s,e in pairs)
    assert all(a[1] < b[0] for a,b in zip(pairs, pairs[1:]))
    edges = [s for s,e in pairs]
    gap = max(b-a for a,b in zip(edges, edges[1:]+[PERIOD+edges[0]]))
    return dict(clocks=clocks, grants=issued, replies=count, visible=visible,
                max_cyclic_gap_ms=ms(gap),
                unobserved_clocks=PERIOD-clocks, slot_sha256=sha256(raw).hexdigest()), pairs


def decode_e9(tx):
    """Yield valid plans in wire order, including full alternate low tags."""
    generation = None
    ended = False
    for batch in tx:
        if batch[0] != 0xe9:
            continue
        assert not ended and batch[-1]==165 and batch[-2]==crc(batch[:-2],8)
        data = batch[4:-4]
        assert 1 <= batch[3] <= 16 and len(data)==int.from_bytes(batch[1:3], 'little')
        assert crc_hqx(data,65535)==int.from_bytes(batch[-4:-2], 'big')
        for i in range(batch[3]):
            op = data[0]
            assert op in (0,1,128,129,130,131) and not ended
            kind, short = op & 3, bool(op & 128)
            alt = 0 if short else data[1]
            n = (3 if kind>=2 else 7+kind) if short else 16+2*alt.bit_count()
            rec, data = data[:n], data[n:]
            assert len(rec)==n
            base = 1 if short else 2
            gen, = struct.unpack_from('<H',rec,base)
            if generation is None:
                generation = gen
            assert generation==gen
            ended = kind==3
            if kind>=2:
                yield kind, short, n, 0, [], i==0
                continue
            slot, tag = struct.unpack_from('<HH', rec, base+2)
            mask = (255 if kind==0 else rec[7]) if short else rec[8]
            assert (kind==0 and 0<slot<1024 and mask==255) or (kind==1 and slot<128 and mask and not alt)
            assert short or rec[15]==1
            rowbits = 0xff6b646d2240 if short else int.from_bytes(rec[9:15],'little')
            tags = iter(struct.unpack_from('<'+str(alt.bit_count())+'H',rec,16) if alt else ())
            rows = []
            for y in range(8):
                low = next(tags) if alt>>y&1 else tag
                assert max(low,tag) < (1<<14)
                if not mask>>y&1:
                    rows.append(())
                    continue
                # Short ROM BG and OBJ consume both planes from ONE reply.
                lo = (low<<4) | (rowbits>>(6*y)&7)
                hi = (tag<<4) | 8 | (rowbits>>(6*y+3)&7)
                if short:
                    assert hi==lo+8 and lo&7==y
                rows.append((lo,) if short else (lo,hi))
            yield kind, short, n, alt, rows, i==0
        assert not data
    assert ended, 'one complete generation including END required'


def demand(tx):
    """Compile each request into (preceding non-read ticks, CHR byte offset)."""
    counts = Counter(bg_tiles=0, obj_tiles=0, zero_tiles=0, tile_bytes=0,
                     bg_rows=0, obj_rows=0, bg_reads=0, obj_reads=0, obj_masked_rows=0)
    idle = 0
    requests = []
    for kind, short, length, alt, rows, first in decode_e9(tx):
        # batch206 WAIT on the first record, READ/CAPTURE for each byte,
        # skip unset bits below the last alternate, CHECK, READY/ENDING.
        idle += int(first)+2*length+alt.bit_length()-alt.bit_count()+2
        if kind==3:
            break
        name = ('bg','obj','zero')[kind]
        counts[name+'_tiles'] += 1
        counts['tile_bytes'] += 32 if kind==1 else 16
        if kind==2:
            idle += 32  # zero tile: FETCH and EMIT on all 16 bytes
        for row in rows:
            if not row:
                idle += 4  # masked OBJ: FETCH and EMIT twice
                counts['obj_masked_rows'] += 1
                continue
            counts[name+'_rows'] += 1
            counts[name+'_reads'] += len(row)
            for addr in row:
                requests.append((idle,addr))
                # Response sampled in WAIT, then one EMIT per output byte.
                idle = 3 if short else 2
        if kind==1:
            idle += 32  # SNES planes 2 and 3 are zero
        idle += 1  # RUN samples tile_done before the next READ
    addr = [a for _,a in requests]
    digest = sha256(b''.join(a.to_bytes(3,'little') for a in addr)).hexdigest()
    assert len(addr)==counts['bg_reads']+counts['obj_reads']
    packets = [q for q in tx if q[0]==0xe9]
    return dict(counts, e9=len(packets), e9_bytes=sum(map(len,packets)),
                e9_sha256=sha256(b''.join(packets)).hexdigest(), rom_reads=len(addr),
                distinct_offsets=len(set(addr)), distinct_rom_rows=len({a & ~8 for a in addr}),
                ordered_offsets_sha256=digest), requests, idle


def service(slots, requests, tail, start):
    edges = [s for s,_ in slots]
    now = start
    wait = reply = 0
    for gap,_ in requests:
        now += gap
        turn,pos = divmod(now,PERIOD)
        i = bisect_left(edges,pos)
        if i==len(edges):
            i = 0
            turn += 1
        grant,done = slots[i]
        wait += turn*PERIOD+grant-now
        reply += done-grant
        now = turn*PERIOD+done
    total = now+tail-start
    assert total==wait+reply+tail+sum(g for g,_ in requests)
    return dict(start_clock=start, service_clocks=total, service_ms=ms(total),
                grant_wait_e8_1423_equivalent=round(wait/KHZ/E8_1423_MS,2),
                grant_wait_ms=ms(wait), response_ms=ms(reply), local_ms=ms(total-wait-reply))


def compare(key,tx):
    """Use one raw packet sequence on all three calendars. Return JSON data."""
    packets = [bytes(p) for p in tx]
    stats,requests,tail = demand(packets)
    samples = {}
    for name,root in [('baseline',scene.NEW),('phase1',NEW/'phase1'),('phase2',NEW/'phase2')]:
        meta,slots = schedule(root,key)
        assert (meta['visible']==0)==(name=='baseline')
        samples[name] = dict(meta, starts=[service(slots,requests,tail,start)
                                         for start in (0,PERIOD//4,PERIOD//2,3*PERIOD//4)])
    return dict(key=key, demand=stats, calendars=samples, khz=KHZ, period=PERIOD,
                reference_e8_us=round(E8_1423_MS*1000,5),
                scope='Repeated saturated slots. Ready plans and output. No SPI/CDC, chunk or queue stalls, DMA or display timing. E8 equivalents are time units, not predicted polls.')
