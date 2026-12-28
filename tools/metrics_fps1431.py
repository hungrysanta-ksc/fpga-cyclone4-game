# SPDX-License-Identifier: MIT
"""Compare DQ4 slot 1B movement logs over the first 5.5 seconds."""
import argparse
from collections import Counter
from itertools import groupby
import json
from math import ceil
from pathlib import Path
from statistics import mean
from struct import Struct

from analyze_dq4_movement1061 import (
    CURRENT_EDITIONS, DM61_BYTES, HEADER, ROW, WINDOW_MS, decode, decode_recording,
)
from compare_ff3_movement1052 import FIELD_MS, TICK_MS, dt

EXPECTED_IDENTITY = (0x9ac62bb9, 1, 18, 0x124ab03d)
DEFAULT_INPUT = Path.home() / "Downloads" / "nes-frame-debug1428 (3).bin"
TRAFFIC = Struct("<26I")
TRAFFIC_MAGIC = 0x31345144
OPCODES = ("D0", "D1", "D2", "D3", "E0", "E1", "E8", "E9", "EA")
DWT_HZ = 84000000


def timing(values):
    samples = sorted(values)
    if not samples:
        return None
    return dict(mean=round(mean(samples), 3), p95=round(samples[ceil(.95 * len(samples)) - 1], 3),
                max=round(samples[-1], 3))


def vblank_count(gap_ms):
    estimate = round(gap_ms / FIELD_MS)
    return str(estimate) if estimate >= 1 and abs(gap_ms - estimate * FIELD_MS) < 4 else "unclassified"


def cadence(times, transition_ms):
    gaps = [b - a for a, b in zip(times, times[1:])]
    buckets = Counter(map(vblank_count, gaps))
    result = dict(count=len(times), fixed_window_fps=round(len(times) * 1000 / WINDOW_MS, 3),
                  first_ms=round(times[0], 3) if times else None,
                  last_ms=round(times[-1], 3) if times else None,
                  gap_ms=timing(gaps), estimated_vblank_intervals=dict(buckets))
    if transition_ms is not None:
        split = {key: Counter() for key in ("before", "crossing", "after")}
        for left, right, gap in zip(times, times[1:], gaps):
            part = "before" if right < transition_ms else "after" if left >= transition_ms else "crossing"
            split[part][vblank_count(gap)] += 1
        result["estimated_vblank_intervals_by_transition"] = {part: dict(counts) for part, counts in split.items()}
    return result


def route(shows):
    runs = []
    for direction, group in groupby(shows, lambda row: row["direction"]):
        rows = list(group)
        first, last = rows[0], rows[-1]
        run = dict(direction_mask=direction, show_count=len(rows),
                   first_ms=round(first["at_ms"], 3), last_ms=round(last["at_ms"], 3))
        for axis in ("x", "y"):
            positions = [row[axis] for row in rows]
            run[axis] = dict(first=positions[0], last=positions[-1], min=min(positions), max=max(positions),
                             changes=sum(a != b for a, b in zip(positions, positions[1:])))
        runs.append(run)
    return dict(direction_runs=runs, show_count_by_direction_mask=dict(Counter(str(row["direction"]) for row in shows)),
                distinct_xy=len({(row["x"], row["y"]) for row in shows}))


def map_intervals(shows):
    # A scroll can dirty 28 visible rows in one bank. Retain the
    # adjacent interval on either side, counting each interval only once.
    groups = {}
    for a, b in zip(shows, shows[1:]):
        key = "either_at_least_28" if max(a["dirty"], b["dirty"]) >= 28 else "both_under_28"
        groups.setdefault(key, []).append(b["at_ms"] - a["at_ms"])
    return {key: dict(count=len(gaps), gap_ms=timing(gaps),
                      estimated_vblank_intervals=dict(Counter(map(vblank_count, gaps))))
            for key, gaps in groups.items()}


def traffic_footer(data, rows):
    if len(data) == DM61_BYTES:
        return None
    if len(data) < DM61_BYTES + TRAFFIC.size:
        raise ValueError("truncated 1431 DQ41 traffic footer")
    fields = TRAFFIC.unpack_from(data, DM61_BYTES)
    magic, intervals, ingress, output, peak_in, peak_out, upload, invalid = fields[:8]
    if magic != TRAFFIC_MAGIC:
        raise ValueError("invalid 1431 DQ41 traffic magic")
    gaps = [(b["arm_ack"] - a["arm_ack"]) & 0xffffffff for a, b in zip(rows, rows[1:])]
    if intervals + invalid != len(gaps):
        raise ValueError("1431 DQ41 interval count does not match DM61")
    if invalid:
        raise ValueError(f"1431 DQ41 has {invalid} invalid DWT or commit intervals")
    if ingress + output != sum(gaps):
        raise ValueError("1431 DQ41 DWT sum does not match the DM61 ACK span")
    if (not peak_in <= ingress <= intervals * peak_in or
            not peak_out <= output <= intervals * peak_out or
            max(peak_in, peak_out) > max(gaps) or upload > 64 * intervals):
        raise ValueError("1431 DQ41 peaks or map upload are outside interval bounds")
    operations = {op: dict(calls=calls, bytes=count)
                  for op, calls, count in zip(OPCODES, fields[8:17], fields[17:], strict=True)}
    if any(op["calls"] > op["bytes"] or bool(op["calls"]) != bool(op["bytes"])
           for op in operations.values()):
        raise ValueError("1431 DQ41 SPI counters disagree")
    return dict(
        scope="first to last recorded ARM ACK, including guard rows beyond the 5500 ms window",
        clock_hz=DWT_HZ, ack_intervals=intervals, invalid_intervals=invalid,
        ack_span_cycles=ingress + output, ack_span_ms=round((ingress + output) * 1000 / DWT_HZ, 3),
        first_generation=rows[0]["gen"], last_generation=rows[-1]["gen"],
        shows_at_or_after_window_end=sum(row["at_ms"] >= WINDOW_MS for row in rows),
        previous_ack_to_commit_cycles=dict(total=ingress, peak=peak_in),
        commit_to_ack_cycles=dict(total=output, peak=peak_out),
        map_upload_bits=upload, spi=operations,
        spi_counter_scope="snapshot deltas at first and last recorded ACK processing, before the last EA",
    )


def measure(data, expected_identity=EXPECTED_IDENTITY):
    identity, edition, rows = decode_recording(data)
    if edition not in CURRENT_EDITIONS:
        raise ValueError("comparison requires a supported DM61 recording")
    if expected_identity is not None and identity != expected_identity:
        raise ValueError(f"expected the DQ4 slot {expected_identity[1]} save at generation {expected_identity[2]} "
                         f"with payload CRC {expected_identity[3]:08x}")
    shows = [row for row in rows if 0 <= row["at_ms"] < WINDOW_MS]
    # A final ACK can cross either edge of the window relative to its SHOW.
    final_times = [row["at_ms"] + dt(row["final"], row["show"]) for row in rows]
    finals = [timestamp for timestamp in final_times if 0 <= timestamp < WINDOW_MS]
    transition = next(((a, b) for a, b in zip(rows, rows[1:])
                       if a["direction"] != b["direction"] and 0 <= b["at_ms"] < WINDOW_MS), None)
    transition_ms = transition[1]["at_ms"] if transition else None
    rom, slot, serial, crc = identity
    result = dict(
        edition=edition, identity=dict(rom_crc32=f"{rom:08x}", slot=slot, generation=serial, payload_crc32=f"{crc:08x}"),
        show=cadence([row["at_ms"] for row in shows], transition_ms),
        final_ack=cadence(finals, transition_ms), route=route(shows),
        adjacent_map_dirty_rows=map_intervals(shows),
        stages_ms=dict(
            previous_final_ack_to_last_tile=timing(dt(b["tile"], a["final"]) for a, b in zip(shows, shows[1:])
                                                   if b["tile"] is not None),
            last_tile_to_seal=timing(dt(row["seal"], row["tile"]) for row in shows if row["tile"] is not None),
            seal_to_show=timing(dt(row["show"], row["seal"]) for row in shows),
            show_to_final_ack=timing(dt(row["final"], row["show"]) for row in shows),
        ),
        first_direction_transition=None,
    )
    if transition:
        a, b = transition
        result["first_direction_transition"] = dict(
            at_show_ms=round(transition_ms, 3), from_mask=a["direction"], to_mask=b["direction"],
            x=b["x"], y=b["y"], generation=b["gen"],
        )
    if edition in (1431, 1432, 1433, 1434, 1435, 1436, 1437, 1438):
        result["traffic_dq41"] = traffic_footer(data, rows)
    return result


def self_test():
    fixture = bytearray(DM61_BYTES)
    rom, slot, serial, crc = EXPECTED_IDENTITY
    HEADER.pack_into(fixture, 0, 0x31364d44, 1431, slot, rom, serial, crc, 6, 0, 1, 0)
    for index, tick in enumerate((10, 2010, 4010, 7049, 7100), 1):
        show, final = tick & 4095, (tick + 1) & 4095
        page = bytes((index, 0, 16 | (2 if index < 3 else 4),
                      0, show & 255, show & 255, final & 255,
                      (show >> 8) << 4, (show >> 8) | ((final >> 8) << 4), 0, 0))
        ROW.pack_into(fixture, HEADER.size + index * ROW.size, tick * 65536, index, index, page, 0, 0)
    for edition in CURRENT_EDITIONS:
        sample = bytearray(fixture)
        sample[4:8] = edition.to_bytes(4, "little")
        result = measure(sample if edition >= 1431 else sample + b"ignored historical tail")
        assert result["edition"] == edition and result["show"]["count"] == 4 and result["final_ack"]["count"] == 3
        assert result["adjacent_map_dirty_rows"]["both_under_28"]["count"] == 3
        assert result["first_direction_transition"]["generation"] == 3
    assert map_intervals([dict(dirty=d, at_ms=i*33) for i,d in enumerate((0,28,29,1,0))])[
        "either_at_least_28"]["count"] == 3
    for edition in (1061, 1062):
        historical = bytearray(fixture[:HEADER.size + 6 * ROW.size])
        historical[4:8] = edition.to_bytes(4, "little")
        identity, rows = decode(historical)
        assert identity == EXPECTED_IDENTITY and len(rows) == 4
    wrong_save, bad_sequence, interrupted, bad_ack = (bytearray(fixture) for _ in range(4))
    wrong_save[16] ^= 1
    interrupted[30] = 1
    bad_sequence[HEADER.size + 2 * ROW.size + 8] = 1
    bad_ack[HEADER.size + 2 * ROW.size + 14] ^= 0x80
    footer = TRAFFIC.pack(TRAFFIC_MAGIC, 4, 0, 7090 * 65536, 0, 3039 * 65536, 20, 0, *([0] * 18))
    traffic = measure(fixture + footer)["traffic_dq41"]
    assert traffic["ack_intervals"] == 4 and traffic["shows_at_or_after_window_end"] == 1
    assert traffic["map_upload_bits"] == 20
    for data, error in ((b"", "truncated DM61 header"), (fixture[:-1], "truncated DM61 block"),
                        (wrong_save, "expected the DQ4 slot"), (bad_sequence, "nonconsecutive"),
                        (interrupted, "incomplete or interrupted"), (bad_ack, "inconsistent final ACK"),
                        (fixture + footer[:-1], "truncated 1431"),
                        (fixture + b"X" + footer[1:], "traffic magic"),
                        (fixture + footer[:4] + bytes(4) + footer[8:], "interval count"),
                        (fixture + footer[:12] + bytes(4) + footer[16:], "DWT sum")):
        try:
            measure(data)
        except ValueError as exc:
            assert error in str(exc), str(exc)
        else:
            raise AssertionError(f"accepted fixture with {error}")
    return dict(accepted_editions=list(CURRENT_EDITIONS), historical_editions=[1061, 1062],
                independent_window_counts=True, traffic_footer_checked=True, rejected_inputs=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recordings", type=Path, nargs="*")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    report = {}
    if args.self_test:
        report["self_test"] = self_test()
    paths = args.recordings or ([] if args.self_test else [DEFAULT_INPUT])
    if paths:
        runs = []
        for index, path in enumerate(paths, 1):
            try:
                data = path.read_bytes()
            except OSError:
                parser.error(f"cannot read recording {index}")
            try:
                runs.append(measure(data))
            except ValueError as exc:
                parser.error(f"recording {index}: {exc}")
        report.update(window_ms=[0, WINDOW_MS], runs=runs)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
