"""Replay the physical A3/B2 cartridge journal using a final ARM link and FPGA source."""
import argparse
import hashlib
import json
import re
import struct
import zlib
from pathlib import Path

from check_ff3_backdrop1046 import captured, check
from check_ff3_sd1043 import fat16
from check_ff12_slot1066 import BUF, FIL, RAM, ROOT_DIR, load, mount_file
from check_tenchi1071 import inspect_plans
from probe_vrc61078 import ROM
from replay_vrc6_slot1079 import mounted
from test_cart_resume1059 import run


def basename(bank):
    return f"871fd397-60000-1{bank}-Akumajou D"


def load_pair(directory):
    pair = {}
    for bank, serial in (("a", 3), ("b", 2)):
        path = directory / (basename(bank) + " (1).nsv")
        data = path.read_bytes()
        header = struct.unpack_from("<9I", data)
        assert header[:7] == (0x5353454e, 1, 0x871fd397, 393216, 1, 21264, serial)
        assert len(data) == 21300
        assert header[7:] == (zlib.crc32(data[36:]), zlib.crc32(data[:32]))
        pair[bank] = (path, data)
    return pair


def select_and_restore(pair, root):
    disk = fat16()
    writer = mounted("release", disk, root)
    writer.u.mem_write(writer.sym["ff3_writing_save"], b"\x01")
    for directory in ("/sd2snes", "/sd2snes/nesstate"):
        writer.u.mem_write(RAM, directory.encode() + b"\0")
        assert writer.call("f_mkdir", RAM) == 0
    for bank, (_, data) in pair.items():
        assert mount_file(writer, ROOT_DIR + basename(bank) + ".nsv", 10) == 0
        writer.u.mem_write(BUF, data)
        assert writer.call("f_write", FIL, BUF, len(data), RAM + 256) == 0
        assert int.from_bytes(writer.u.mem_read(RAM + 256, 4), "little") == len(data)
        assert writer.call("f_close", FIL) == 0
    report = {}
    for mode in ("debug", "release"):
        m = mounted(mode, disk[:], root)
        assert load(m, 0)
        assert bytes(m.state) == pair["a"][1][36:] and m.flags == 0
        report[mode] = dict(selected="1a", serial=3, payload_bytes=len(m.state))
    return report


def check_pixels(log, root, payload):
    text = log.read_text(errors="replace")
    assert f"# NEUTRAL serial=3 crc={zlib.crc32(payload):08x}" in text
    assert "# PASS VRC6 physical slot transport" in text
    frames = re.findall(r"# REPLAY frame=(\d+) up=0 valid=1 err=0+ patch=0+ .*?pad=(\d+) ops=(\d+)", text)
    assert [int(row[0]) for row in frames] == [1, 2, 3]
    assert int(frames[-1][1]) > int(frames[0][1])
    assert int(frames[-1][2]) > int(frames[0][2])
    sources = {int(f): bytes.fromhex(p) for f,p in re.findall(r"^# SOURCE (\d+) ([0-9a-f]+)$", text, re.M)}
    assert sources.keys() == {3} and len(sources[3]) == 57344
    records = [(f,g) for f,g in captured(log) if f in sources]
    pattern = ROM.read_bytes()[16+262144:]
    report = {}
    for mode in ("debug", "release"):
        rendered = check(root/mode/"link/src", [], records, board=0x8d, inspect_frame=inspect_plans(sources, pattern))
        assert rendered.keys() == sources.keys() and rendered[3]["reconstructed_mismatches"] == 0
        report[mode] = rendered[3]
    return dict(fields=len(frames), pad_latches=int(frames[-1][1]), cpu_ops=int(frames[-1][2]), pixels=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("link", "rtl", "verify"))
    parser.add_argument("--root", required=True, type=Path, help="probe with debug/link and release/link")
    parser.add_argument("--slots", default=Path.home()/"Downloads", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--board", type=Path, help="routed board sources for rtl")
    args = parser.parse_args()
    root, out = args.root.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    pair = load_pair(args.slots)
    if args.action == "rtl":
        if args.board is None:
            parser.error("--board is required for rtl")
        run(24, vrc_slot="a", vrc_board=args.board.resolve(), vrc_spi=True, vrc_short=True,
            vrc_file=pair["a"][0], vrc_output=out)
        return
    report = dict(slots={k: hashlib.sha256(d).hexdigest() for k,(_,d) in pair.items()},
                  arm=select_and_restore(pair, root))
    if args.action == "verify":
        report["rtl"] = check_pixels(out/"resume-24-vsim.log", root, pair["a"][1][36:])
    (out/(args.action+"-"+root.name+".json")).write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    main()
