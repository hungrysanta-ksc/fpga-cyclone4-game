# SPDX-License-Identifier: MIT
"""Replay DQ4 save selection and the movement recorder gate on a RAM-only FAT16 card."""
import argparse
import json
from pathlib import Path
from struct import pack, unpack
from zlib import crc32

from check_ff12_slot1066 import boot, fat16, install, install_file
from slots_fps1431 import BANKS, HEADER, PROBES, ROM_BYTES, ROM_CRC, ROM_NAME, verify_bank


IDENTITY = {1: (ROM_CRC, 1, 18, 0x124ab03d), 2: (ROM_CRC, 2, 13, 0xa442e834)}
SELECTED = {1: "1b", 2: "2a"}
FOREIGN_CRC = 0xf0bb7202


def arguments(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--downloads", type=Path, default=Path.home() / "Downloads")
    parser.add_argument("--motion", type=Path)
    parser.add_argument("--edition", type=int, choices=(1431, 1432, 1433, 1434, 1435, 1436, 1437, 1438, 1439, 1440, 1441, 1442, 1443, 1444))
    args = parser.parse_args()
    if args.edition is None:
        args.edition = next((n for n in (1431, 1433, 1434, 1435, 1436, 1437, 1438, 1439, 1440, 1441, 1442, 1443, 1444) if args.motion and f"nes-window{n}" in args.motion.parts), 1432)
    if args.motion is None:
        trial = {1433: "shared", 1434: "prefix", 1436: "turn", 1437: "pan", 1438: "trial", 1439: "trial", 1440: "trial", 1441: "trial", 1442: "trial", 1443: "trial", 1444: "trial"}.get(args.edition, "motion")
        args.motion = PROBES / f"nes-window{args.edition}" / trial
    return args


def inputs(downloads):
    def path(key):
        suffix = " (1)" if key == "2a" else ""
        return downloads / f"{ROM_CRC:08x}-{ROM_BYTES:x}-{key}-Dragon Que{suffix}.nsv"

    images = {key: path(key).read_bytes() for key in BANKS}
    banks = {key: verify_bank(key, raw) for key, raw in images.items()}
    for slot, key in SELECTED.items():
        a, b = (banks[f"{slot}{bank}"]["generation"] for bank in "ab")
        winner = f"{slot}b" if 0 < (b - a) % 2**32 < 2**31 else f"{slot}a"
        if key != winner or IDENTITY[slot] != (ROM_CRC, slot, banks[key]["generation"],
                                               int(banks[key]["payload_crc32"], 16)):
            raise ValueError(f"unexpected current DQ4 journal for slot {slot}")
    return images, banks


def make_card(args, mode, images, guards=False):
    card = fat16()
    installer = boot(args.motion, mode, card, ROM_NAME)
    # The download suffix is local. The actual FatFS name accepts a ten-character title.
    for i, (key, raw) in enumerate(images.items()):
        (install_file if i else install)(installer, raw, f"{ROM_CRC:08x}-100000-{key}-Dragon Que.nsv")
    if guards:
        # Synthetic metadata on the in-memory card only. Keep payload CRC and bytes intact.
        for rom, slot in ((FOREIGN_CRC, 1), (ROM_CRC, 3), (ROM_CRC, 4)):
            raw = images["2a"]
            fields = list(HEADER.unpack_from(raw))
            fields[2], fields[4] = rom, slot
            fields[8] = crc32(pack("<8I", *fields[:8]))
            install_file(installer, HEADER.pack(*fields) + raw[HEADER.size:], f"{rom:08x}-100000-{slot}a.nsv")
    return card


def start(args, mode, card):
    m = boot(args.motion, mode, card, ROM_NAME)
    for name, value in (("nes_board_id", b"\x84"), ("nes_cart_battery", b"\x02"),
                        ("nes_cart_bytes", pack("<I", ROM_BYTES))):
        m.u.mem_write(m.sym[name], value)
    m.battery = bytearray(8192)
    return m


def restore(m, slot, raw, rom=ROM_CRC):
    m.rom(rom)
    m.flags = 3
    m.u.mem_write(m.sym["ff3_next_slot"], bytes([slot]))
    payload = raw[HEADER.size:]
    if slot:
        m.state = bytearray(len(payload))
    if not m.call("nes_restore_boot_battery", instructions=480000000) or m.flags:
        raise AssertionError(f"restore/resume failed for slot {slot}")
    if (m.state if slot else m.battery) != payload or m.writes:
        raise AssertionError(f"payload mismatch or unexpected FAT write for slot {slot}")


def check_header(m, edition, slot, provenance):
    m.call("nes_budget210_reset")
    words = unpack("<8I", m.u.mem_read(m.sym["ptrcache"], 32))
    expected = (0x31364d44, edition, slot, *provenance, 0, 0)
    if words != expected:
        raise AssertionError((words, expected))
    return words[2]


def replay(args, mode, images):
    debug = mode == "debug"
    card = make_card(args, mode, images, guards=debug)
    before = bytes(card)
    m = start(args, mode, card)
    armed = {}
    for slot, key in SELECTED.items():
        restore(m, slot, images[key])
        if debug:
            _, _, serial, crc = IDENTITY[slot]
            expected = slot if args.edition in (1432, 1433, 1434, 1435, 1436, 1437, 1438, 1439, 1440, 1441, 1442, 1443, 1444) or slot == 1 else 0
            armed[slot] = check_header(m, args.edition, expected, (ROM_CRC, serial, crc))
    result = dict(restored_banks=list(SELECTED.values()), payloads_and_resume=True)
    if debug:
        # Reuse the same MCU, so stale state from slot 2 is observable on battery boot.
        restore(m, 0, images["0b"])
        stale = IDENTITY[2][2:]
        prior = (ROM_CRC, *stale) if args.edition == 1431 else (0, 0, 0)
        check_header(m, args.edition, 0, prior)
        for slot in (3, 4):
            restore(m, slot, images["2a"])
            armed[slot] = check_header(m, args.edition, slot if args.edition in (1432, 1433, 1434, 1435, 1436, 1437, 1438, 1439, 1440, 1441, 1442, 1443, 1444) else 0, (ROM_CRC, *stale))
        restore(m, 1, images["2a"], FOREIGN_CRC)
        check_header(m, args.edition, 0, (FOREIGN_CRC, *stale))
        m.u.mem_write(m.sym["ff3_next_slot"], b"\x05")
        if m.call("nes_restore_boot_battery"):
            raise AssertionError("accepted invalid checkpoint slot 5")
        check_header(m, args.edition, 0, (0, 0, 0) if args.edition in (1432, 1433, 1434, 1435, 1436, 1437, 1438, 1439, 1440, 1441, 1442, 1443, 1444) else (FOREIGN_CRC, *stale))
        result.update(armed_slot_by_restore=armed, synthetic_slots=[3, 4], foreign_rom_disarmed=True,
                      battery_disarmed=True, session_provenance_cleared=not any(prior), invalid_slot_rejected=True)
    if m.writes or before != card:
        raise AssertionError("restore changed FAT16 card")
    return dict(result, card_sectors_written=0)


def main():
    args = arguments(__doc__)
    images, banks = inputs(args.downloads)
    arm = {mode: replay(args, mode, images) for mode in ("debug", "release")}
    if inputs(args.downloads)[0] != images:
        raise AssertionError("source saves changed during replay")
    print(json.dumps(dict(edition=args.edition, banks=banks, selected=SELECTED, arm=arm,
                          user_saves_unchanged=True), indent=2))


if __name__ == "__main__":
    main()
