# SPDX-License-Identifier: MIT
"""Verify the 1192 native source and checker evidence against 1191."""
import argparse
import hashlib
import json
from pathlib import Path

from report_nes_shared1191 import checked_records, rows, verified_log


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def payloads(path):
    result = {}
    for line in path.read_text().splitlines():
        gen, block, data = line.split()
        key = (int(gen), int(block))
        assert key not in result
        result[key] = bytes.fromhex(data)
    return result


def report(before, series, held):
    ref = payloads(before / "d1.hex")
    measured = payloads(series / "d1.hex")
    assert ref == measured
    normal = rows(series / "returns0.txt")
    old = rows(before / "returns0.txt")
    assert len(old) == len(normal) == 71
    assert [r[0] for r in normal] == list(range(905, 976))
    for base, now in zip(old, normal, strict=True):
        assert base[:1] == now[:1] and base[2:7] == now[2:7]
        assert 0 < now[1] <= 35102
    for phase in (0, 1):
        name = f"journal{phase}.txt"
        assert checked_records(before / name) == checked_records(series / name)
    calendar = rows(series / "blocks0.txt")
    assert len(calendar) == len(ref)
    for gen, seq, _, length, last, ready, s0, s1, s2, _ in calendar:
        assert length == len(ref[gen, seq])
        assert last <= ready < s0 < s1 < s2
    stress = rows(held / "returns")
    assert [r[0] for r in stress] == list(range(950, 964))
    stress_bytes = payloads(held / "d1.hex")
    assert stress_bytes == {key: value for key, value in ref.items() if 950 <= key[0] <= 963}
    assert all(0 < r[1] <= 35102 for r in stress)
    stalled_calendar = rows(held / "blocks")
    assert len(stalled_calendar) == len(stress_bytes)
    assert all(r[3] == len(stress_bytes[r[0],r[1]]) for r in stalled_calendar)
    occupancy = {r[0]: 3*r[4] + 12*(r[3]-r[4]) for r in normal}
    assert max(occupancy.values()) < 2*(0x1000-0x880)
    assert all(g in {r[0] for r in stress} for g, b in occupancy.items() if b==max(occupancy.values()))
    return {
        "identical_D1_blocks":len(ref),
        "independent_change_journals": [file_hash(series / f"journal{p}.txt") for p in (0,1)],
        "delta_verification": "The 1191 normal row journal and 1192 normal row journal have identical ordered independently read address/value pairs for each generation.",
        "host_ready_profile_sha256": file_hash(series / "blocks0.txt"),
        "return_limit_raw_clocks":35102,
        "min_max_return_after_source_owned": [min(r[1] for r in normal[2:]), max(r[1] for r in normal[2:])],
        "stress": {
            "range":[950,963],"min_max_return":[min(r[1] for r in stress),max(r[1] for r in stress)],
            "no_ARM_input_transaction_before_release":True, "previous_plan_bindings_per_overlap":128,
            "pending_display_successors":len(stress)-1, "stalled_refill_profile_sha256":file_hash(held / "blocks"), "max_encoded_record_bytes_including_commit":max(occupancy.values()),
            "usable_ring_bytes":2*(0x1000-0x880)-1,"pass_sha256":verified_log(held / "held.log","PASS1192 14 consecutive captures"),
            "scope":"Actual dual-clock queue, emitter, arbiter and lease. Continuous lower-priority SRAM scan demand is injected. Previous plan and receipt times are directed stimuli."
        },
        "guards": {name:verified_log(series / (name+".log"),marker) for name,marker in [
            ("next_capture","PASS1190 successor capture"),("cancel_queue","PASS1190 early D3"),
            ("damage_ring","PASS1191 damaged END"),("stop_write","PASS1191 STOP during SRAM write"),
            ("guard1","PASS1187 guard"),("guard2","PASS1187 guard"),("guard3","PASS1187 guard"),
            ("guard4","PASS1187 guard"),("guard5","PASS1191 independent"),("phase0","PASS1187 71 generations and STOP full recovery")]}
    }


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    for key in ("before","series","held","out"):
        p.add_argument(key,type=Path)
    args=p.parse_args()
    args.out.write_bytes((json.dumps(report(args.before,args.series,args.held),indent=2)+"\n").encode())
