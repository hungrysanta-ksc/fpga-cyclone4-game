# SPDX-License-Identifier: MIT
"""Compare final-board source ownership and checked map bytes to the 1192 replay."""
import argparse
import json
from pathlib import Path

from report_nes_guards1192 import report, file_hash
from report_nes_shared1191 import verified_log, rows


def verify(probes):
    previous = probes / "nes-input1192/series01"
    work = probes / "nes-board1193"
    board = work / "fit03/inputs"
    normal = work / "series03"
    held = work / "held03"
    queue = probes / "nes-queue1193/unit01"
    result = report(previous, normal, held)
    result["delta_verification"] = (
        "The 1192 and 1193 journals contain the same independently read address/value pairs "
        "in the same order for each generation in both phase inputs.")
    # The reference schema is in raw clocks for release and in host ticks for scanner timing.
    def differences(old, new, index):
        lhs, rhs = rows(old), rows(new)
        assert [r[0] for r in lhs] == [r[0] for r in rhs]
        values = [b[index] - a[index] for a, b in zip(lhs, rhs, strict=True)]
        return {"range": [min(values), max(values)], "changed": sum(v != 0 for v in values)}
    result["release_delta_raw_clocks"] = differences(previous / "returns0.txt", normal / "returns0.txt", 1)
    result["scanner_delta_host_ticks"] = differences(previous / "durations0", normal / "durations0", 1)
    source_names = ["nes_row_cart1187", "nes_row_scan1188", "nes_row_spool1189", "nes_native_queue1191"]
    result["board_input_sha256"] = {name: file_hash(board / (name + ".sv")) for name in source_names}
    assert result["board_input_sha256"]["nes_native_queue1191"] == file_hash(queue / "inputs/nes_native_queue1191.sv")
    result["qualified_queue_equivalence"] = verified_log(queue / "sim/unit.log", "PASS1191 input ring")
    result["rolling_history_equivalence"] = verified_log(work / "span-differential01/vsim.log", "PASS1193 row scanner exact bus/changes")
    result["column_directory"] = verified_log(work / "column01/sim.log", "PASS1193 column directory")
    for test, marker in [("input_lease1192_tb", "PASS1192"), ("spool1189_tb", "PASS1189"),
                         ("snapshot1192_tb", "PASS1192 snapshots"), ("snapshot1192_tb-shift", "PASS1192 snapshots"),
                         ("plan569_tb", "PASS569"), ("plan569_tb-shift", "PASS569")]:
        result["guards"][test] = verified_log(work / ("small03/" + test + ".log"), marker)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probes", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_bytes((json.dumps(verify(args.probes), indent=2) + "\n").encode("utf-8"))
