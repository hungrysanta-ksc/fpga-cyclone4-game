# SPDX-License-Identifier: MIT
"""Compare the linked ARM receivers at the 1194 source epochs with a continuous 65816."""
import argparse
import json
from pathlib import Path

from report_nes_consumer1193 import collect, comparison
from report_nes_consumer1194 import input_frames
from report_nes_dma1191 import read_dma
from report_nes_lease1185 import BLANK, CLOCK, digest, rows


def block_costs(folder):
    """Account for elapsed check and pre-D1 time separately from wire bytes."""
    costs = {}
    for line in (folder / "arm-timeline.jsonl").read_text().splitlines():
        arm = json.loads(line)
        gen = arm["request"]["gen"]
        if gen == 976:
            continue
        wire = arm["wire"]
        d1 = [r for r in wire if r[0] == "D1"]
        d2 = [r for r in wire if r[0] == "D2"]
        assert len(d1) == len(d2)
        checks = []
        for index, (data, ack) in enumerate(zip(d1, d2)):
            assert data[3] == ack[3] == index and data[2] <= ack[1]
            begin = d2[index - 1][2] if index else arm["request"]["start"]
            checks.append((data[4], data[1] - begin, data[2] - data[1],
                           ack[1] - data[2], ack[2] - ack[1]))
        assert sum(sum(r[1:]) for r in checks) == d2[-1][2] - arm["request"]["start"]
        costs[gen] = checks
    return costs


def interval_deltas(before, after):
    assert len(before) == len(after) == 69
    return [
        [round((b-a)/BLANK), round((d-c)/BLANK)]
        for a, b, c, d in zip(before, before[1:], after, after[1:])
    ]


def phase_report(reference, candidate, stop):
    old, new, recovered = (collect(folder) for folder in (reference, candidate, stop))
    changes = comparison(old, new)
    assert changes["identical_source_epochs"] == 69
    assert old["first_master"] == new["first_master"]
    assert recovered["cold_full"] == [916, 917]
    assert max(new["public_lines"] + recovered["public_lines"]) <= 246
    for f in ("readback.txt", "board_bus.txt", "sides.txt"):
        assert digest(reference / f) == digest(candidate / f), f
    # First/last byte spacing and readback slack follow the actual beam phase.
    assert [r[:3] for r in rows(reference / "traffic.txt")] == [
        r[:3] for r in rows(candidate / "traffic.txt")]
    old_dma, _ = read_dma(reference / "dma-events")
    new_dma, _ = read_dma(candidate / "dma-events")
    for g in range(907, 976):
        assert [(d["kind"], d["bytes"]) for d in old_dma[g]] == [
            (d["kind"], d["bytes"]) for d in new_dma[g]]

    baseline, tested = (input_frames(folder, True) for folder in (reference, candidate))
    prev, curr = (block_costs(folder) for folder in (reference, candidate))
    assert baseline.keys() == tested.keys() == prev.keys() == curr.keys()
    for g in baseline:
        assert baseline[g]["capture_end"] == tested[g]["capture_end"]
        assert [r[0] for r in prev[g]] == [r[0] for r in curr[g]]
    per_frame = {}
    for g in baseline:
        delta = [sum(a[i] - b[i] for a, b in zip(prev[g], curr[g])) for i in range(1, 5)]
        start_gain = baseline[g]["previous_bus_start_from_seal"] - tested[g]["previous_bus_start_from_seal"]
        commit_gain = baseline[g]["COMMIT_D2_from_seal"] - tested[g]["COMMIT_D2_from_seal"]
        assert start_gain + sum(delta) == commit_gain
        per_frame[g] = [start_gain, *delta, commit_gain]
    g = 975
    block_rows = [
        [i, a[0], a[3], b[3], a[3]-b[3], a[1], b[1], a[1]-b[1]]
        for i, (a, b) in enumerate(zip(prev[g], curr[g]))
    ]
    intervals = interval_deltas(old["publications"], new["publications"])
    assert len(intervals) == 68
    assert [sum(col) for col in zip(*intervals)] == [old["vblanks"], new["vblanks"]]
    changes["last_effective_ACK_gain"] = old["last_effective_ACK"] - new["last_effective_ACK"]
    origin = baseline[g]["capture_end"]
    target = [v-origin for v in old["g975"]["preceding_246_end_bracket"]]
    cases = {}
    for label, case, source, folder in (("1194", old, baseline, reference), ("1195", new, tested, candidate)):
        sample = case["g975"]
        oam_count, first_oam, _, last_oam, last_oam_line = rows(folder / "oam-port")[-1][1:]
        assert oam_count == 62 and first_oam <= last_oam < sample["publish"]
        packet_times = [(op, t) for gen, op, size, t in rows(folder / "packets") if gen == g]
        map_ack = [t for op, t in packet_times if op == 2]
        final_packet = [t for op, t in packet_times if op == 7]
        assert len(map_ack) == len(final_packet) == 1
        by_source = {k: v for k, v in source[g].items() if k not in ("blocks", "capture_end")}
        by_source.update(
            first_ready_port_read=sample["ready_6069"][3]-origin, map_descriptor_ACK=map_ack[0]-origin,
            first_DMA=sample["DMAs"][0]["start"]-origin,
            DMA=[dict(kind=d["kind"], bytes=d["bytes"], start=d["start"]-origin,
                      start_line=d["line"], last_bus=d["last_bus"]-origin, last_line=d["last_line"]) for d in sample["DMAs"]],
            last_OAM_port=last_oam-origin, last_OAM_line=last_oam_line, publish=sample["publish"]-origin,
            publish_line=sample["publish_line"], op7_601C=final_packet[0]-origin,
            final_65816_ACK=sample["final_ACK"]-origin, final_ARM_E0=sample["ARM_E0"]-origin,
            checked_minus_target_246_upper=source[g]["checked_from_seal"]-target[1],
            published_by_earlier_246=sample["publish"]-origin<=target[1],
        )
        assert sample["publish"]-origin < target[0] or sample["publish"]-origin > target[1], "ambiguous line-end bracket"
        cases[label] = by_source
    for case in (old, new, recovered):
        del case["publications"], case["captures"], case["g975"]
    return dict(control=old, candidate=new, stop=recovered, change=changes,
                g975_target_246_from_seal=target, g975_from_seal=cases,
                g975_public_VBlank_gain=round((cases["1194"]["publish"]-cases["1195"]["publish"])/BLANK),
                g975_block_costs=block_rows, interval_VBlanks_1194_1195=intervals,
                per_generation_commit_gain_components=per_frame)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reference", "candidate", "stop", "eager", "late", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--elfs", type=Path, nargs=4, required=True)
    args = parser.parse_args()
    reference_report = Path(__file__).resolve().parents[1] / "analysis/nes-timing1194.json"
    prior = json.loads(reference_report.read_bytes())
    for name, folder in (("eager", args.eager), ("backlog", args.late)):
        for file, sha256 in prior["input_bindings"][name].items():
            assert digest(folder / file) == sha256, (name, file)
    hashes = list(map(digest, args.elfs))
    assert hashes[:2] == [prior["elf_sha256"][n] for n in ("candidate", "candidate_fixture")]
    result = dict(master_clock_hz=CLOCK, ARM_clock_hz=84000000, ARM_clocks_per_instruction=3,
        source="907..975 (69 screens, 68 publication intervals). Exact 1194 candidatepaired03 capture epochs.",
        scope="Linked ARM instructions with measured RTL D1 bytes, offer/backlog timing and scheduled SPI. The continuous Mesen test ROM executes DMA and display. Source and side-port schedules are replayed.",
        gain_sign="Positive values are clocks saved by 1195 relative to 1194.",
        block_columns=["zero_based_index", "D1_wire_bytes", "1194_D1_end_to_D2_start", "1195_D1_end_to_D2_start",
                       "check_gain", "1194_pre_D1", "1195_pre_D1", "pre_D1_gain"],
        commit_columns=["previous_bus_start_gain", "pre_D1_gain", "D1_wire_gain", "D1_end_to_D2_start_gain",
                        "D2_wire_gain", "COMMIT_D2_gain"],
        pre_D1="Elapsed time since previous D2 (first block: previous bus start), including polls, other transactions and readiness waits.",
        board_bindings=prior["input_bindings"], elfs=dict(zip(("1194", "1194_fixture", "1195", "1195_fixture"), hashes)))
    for p in ("phase1", "phase2"):
        result[p] = phase_report(args.reference / p, args.candidate / p, args.stop / p)
        assert result[p]["control"]["hashes"] == prior[p]["candidate"]["hashes"], (p, "baseline reproduction")
    args.output.write_bytes((json.dumps(result, indent=2)+"\n").encode())


if __name__ == "__main__":
    main()
