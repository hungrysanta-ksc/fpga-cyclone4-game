"""Decode the fixed 5.5 s Dragon Quest IV movement window and match repeats."""
import argparse
import json
from pathlib import Path
from statistics import mean
from struct import Struct
from compare_ff3_movement1052 import HEADER, TICK_MS, dt, summary

ROW = Struct("<IHH11sBH")
WINDOW_MS = 5500
DM61_BYTES = HEADER.size + 340 * ROW.size
CURRENT_EDITIONS = (1428, 1430, 1431, 1432, 1433, 1434, 1435, 1436, 1437)


def decode_recording(data):
    if len(data) < HEADER.size:
        raise ValueError("truncated DM61 header")
    magic, edition, slot, rom, serial, crc, used, _, done, misses = HEADER.unpack_from(data)
    modern = edition in CURRENT_EDITIONS
    slots = (1, 2, 3, 4) if edition in (1432, 1433, 1434, 1435, 1436, 1437) else (1,)
    if not (modern or edition in (1061, 1062)) or (magic, rom) != (0x31364d44, 0x9ac62bb9) or slot not in slots:
        raise ValueError("requires a DQ4 movement recording for a supported slot")
    if modern and len(data) < DM61_BYTES:
        raise ValueError("truncated DM61 block")
    if done != 1 or misses or not 3 <= used <= 340 or len(data) < HEADER.size + used * ROW.size:
        raise ValueError(f"incomplete or interrupted recording: rows={used}, status={done}, missing={misses}")
    rows = []
    for i in range(1, used):
        ack, x, y, p, dirty, tiles = ROW.unpack_from(data, HEADER.size + i * ROW.size)
        flags = p[2]
        if not flags & 16:
            raise ValueError("direction trigger was lost")
        gen = int.from_bytes(p[:2], "little")
        if modern and (flags & 0xc0 or p[10] & 0xf0):
            raise ValueError(f"invalid DM61 page bits at row {i}")
        move = p[9] | ((p[10] & 15) << 8)
        show = p[5] | ((p[8] & 15) << 8)
        if not rows:
            at = (((show - move + 2048) % 4096) - 2048) * TICK_MS
            if at < -20:
                raise ValueError("ambiguous first publication")
        else:
            prev = rows[-1]
            gap = dt(show, prev["show"])
            ack_gap = ((ack - prev["arm_ack"]) & 0xffffffff) / 84000
            if move != prev["move"] or gap <= 0 or abs(ack_gap - gap) > 10:
                raise ValueError("inconsistent FPGA/ARM timestamps")
            if modern and ((gen - prev["gen"]) & 0xffff) != 1:
                raise ValueError(f"nonconsecutive publication generation at row {i}")
            at = prev["at_ms"] + gap
        rows.append(dict(index=i, at_ms=at, gen=gen, x=x, y=y,
                         direction=flags & 15, arm_ack=ack, move=move, show=show, dirty=dirty,
                         tile_bytes=tiles, tile=(p[3] | ((p[7] & 15) << 8)) if flags & 32 else None,
                         seal=p[4] | ((p[7] >> 4) << 8), final=p[6] | ((p[8] >> 4) << 8)))
        if modern and len(rows) > 1:
            final_gap = gap + dt(rows[-1]["final"], show) - dt(prev["final"], prev["show"])
            if dt(prev["final"], prev["show"]) > gap or final_gap <= 0 or abs(final_gap - ack_gap) > 10:
                raise ValueError(f"inconsistent final ACK timestamp at row {i}")
    if rows[-1]["at_ms"] < WINDOW_MS:
        raise ValueError("recording ended before the fixed window")
    return (rom, slot, serial, crc), edition, rows


def decode(data):
    identity, _, rows = decode_recording(data)
    return identity, [r for r in rows if 0 <= r["at_ms"] < WINDOW_MS]


def analyze(paths):
    result, bins, identity = {}, [], None
    for path in paths:
        key, rows = decode(path.read_bytes())
        if identity is not None and identity != key:
            raise ValueError("different restored journal identities")
        identity = key
        stats = summary(rows)
        stats["fixed_window_fps"] = round(len(rows) * 1000 / WINDOW_MS, 3)
        result[str(path)] = stats
        groups = {}
        for a, b in zip(rows, rows[1:]):
            pos = (b["x"], b["y"], b["direction"], b["dirty"], b["tile_bytes"])
            groups.setdefault(pos, []).append(b["at_ms"] - a["at_ms"])
        bins.append(groups)
    matched = set.intersection(*(set(b) for b in bins))
    return dict(identity=identity, runs=result, common_workload_positions=len(matched),
                equal_weight_gap_ms=[round(mean(mean(b[k]) for k in matched), 3) for b in bins] if matched else [])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recordings", type=Path, nargs="+")
    print(json.dumps(analyze(parser.parse_args().recordings), indent=2))
