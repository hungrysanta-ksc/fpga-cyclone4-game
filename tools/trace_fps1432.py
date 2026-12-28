# SPDX-License-Identifier: MIT
"""Follow a linked DQ4 restore through the ARM DM61 recorder with modeled receipts."""
import json
from struct import pack

from analyze_dq4_movement1061 import DM61_BYTES, HEADER
from check_ff3_backdrop1046 import layouts
from check_ff3_sd1043 import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1,
    UC_ARM_REG_R2, UC_ARM_REG_R3, UC_HOOK_CODE, crc8,
)
from metrics_fps1431 import TRAFFIC, measure as measure1431
from slots_fps1432 import IDENTITY, SELECTED, arguments, check_header, inputs, make_card, restore, start
from trace_fps1431 import DWT, FRAME_CYCLES, MAX_FRAME, OP_BYTES


def record(args, card, images, slot, case="normal"):
    src = args.motion / "debug/link/src"
    m = start(args, "debug", card)
    restore(m, slot, images[SELECTED[slot]])
    rom, _, serial, crc = IDENTITY[slot]
    armed = slot if args.edition in (1432, 1433, 1434, 1435, 1436, 1437) or slot == 1 else 0
    u = m.u
    u.hook_del(m.hooks["nes_runtime165_step"])
    names = ("nes_native165", "nes_native_runtime165", "nes_native_video165",
             "nes_native_sink165", "nes_resident211", "nes_plan200")
    rx, runtime, video_layout, sink_layout, resident_layout, plan_layout = layouts(src, names)
    u.mem_map(0x21000000, 0x20000)
    u.mem_map(0xe0001000, 4096)
    u.mem_map(0xe000e000, 4096)
    receiver, video, resident = 0x21000000, 0x21008000, 0x21010000
    ticks_callback, service_callback, wire_callback = 0x21018000, 0x21018004, 0x21018008
    session = m.sym["native_runtime165"]
    sink, plan = (session + runtime[field] for field in ("sink", "plan"))

    def put(address, fmt, *values):
        u.mem_write(address, pack("<" + fmt, *values))

    def local(stem):
        matches = [m.sym[name] for name in m.sym if name.split(".")[0] == stem]
        if len(set(matches)) != 1:
            raise ValueError(f"expected one linked symbol for {stem}")
        return matches[0]

    check_header(m, args.edition, armed, (rom, serial, crc))
    m.call("nes_cost471_begin")
    put(m.sym["nes_cost471_available"], "I", 1)

    for name, value in (("receiver", receiver), ("video", video), ("resident", resident),
                        ("ticks", ticks_callback | 1), ("service", service_callback | 1), ("limit", 1000)):
        put(session + runtime[name], "I", value)
    for name, value in (("transfer", wire_callback | 1), ("guard", service_callback | 1),
                        ("sink", sink), ("poll_limit", 1)):
        put(plan + plan_layout[name], "I", value)
    for address in (ticks_callback, service_callback, wire_callback):
        put(address, "H", 0x4770)  # BX LR if the mapped callback is entered.

    ack_key = local("ack_key")
    ack_clock = local("ack_clock")
    first_clock = 0xff000000
    move_stamp = ((first_clock + FRAME_CYCLES) // 65536 - 40) & 4095
    retire = []
    queries = []

    def callback(cpu, pc, size, name):
        ret = 1
        if name == "ticks":
            ret = gen * FRAME_CYCLES // 840000
        elif name == "page905":
            assert cpu.reg_read(UC_ARM_REG_R1) == 256
            queries.append(gen)
            page = bytearray(16)
            page[1] = 0xd2
            page[2:4] = pack("<H", gen)
            # DM61 observes the SNES pad nibble, distinct from the NES serial pad.
            direction = (2, 4) if slot == 1 else (8, 1)
            page[4] = 0 if not gen or case == "neutral" else 0x30 | direction[int(gen >= 72)]
            stamps = [(ack // 65536 - n) & 4095 for n in (15, 6, 1, 0)]
            page[5:9] = bytes(stamp & 255 for stamp in stamps)
            page[9] = (stamps[0] >> 8) | ((stamps[1] >> 8) << 4)
            page[10] = (stamps[2] >> 8) | ((stamps[3] >> 8) << 4)
            page[11] = move_stamp & 255
            page[12] = move_stamp >> 8
            page[15] = 0x5a
            cpu.mem_write(cpu.reg_read(UC_ARM_REG_R0), bytes(page))
        elif name == "nes_sink212_seal":
            put(ack_key, "I", 65536 | gen)
            put(ack_clock, "I", ack & 0xffffffff)
            put(DWT, "I", ack & 0xffffffff)
            put(sink + sink_layout["displayed"], "B", 1)
            put(sink + sink_layout["last_generation"], "H", gen)
            put(sink + sink_layout["generation"], "H", gen)
            put(plan + plan_layout["generation"], "H", gen)
            for flag in ("started", "finished"):
                put(plan + plan_layout[flag], "B", 1)
            if case == "bad_commit" and gen == 10:
                put(m.sym["commit_gen915"], "H", gen + 1)
        elif name == "wire":
            tx, dst, length = (cpu.reg_read(reg) for reg in (UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3))
            op = cpu.mem_read(tx, 1)[0]
            if op == 0xea:
                assert length == 7 and cpu.mem_read(tx + 1, 2) == pack("<H", gen)
                retire.append(gen)
            else:
                assert op == 0xe8 and length == 20
                reply = bytearray(20)
                reply[1:4] = b"\xd7\x04\x01"
                reply[19] = crc8(reply[1:19])
                cpu.mem_write(dst, bytes(reply))
        cpu.reg_write(UC_ARM_REG_R0, ret)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for name in ("page905", "nes_sink212_seal", "nes_resident211_begin",
                 "nes_sink212_begin", "nes_native_video211_plan", "nes_plan200_end"):
        address = m.sym[name] & ~1
        u.hook_add(UC_HOOK_CODE, callback, name, address, address)
    for name, address in (("ticks", ticks_callback), ("service", service_callback), ("wire", wire_callback)):
        u.hook_add(UC_HOOK_CODE, callback, name, address, address)

    for gen in range(MAX_FRAME + 2):
        ack = first_clock + gen * FRAME_CYCLES
        tail_cycles = 1100000 + gen % 3 * 100000
        commit = (ack - tail_cycles) & 0xffffffff
        put(DWT, "I", commit)
        for op, count in OP_BYTES.items():
            m.call("nes_cost471_op", int(op, 16), count, commit)
        put(receiver + rx["state"], "B", 4)  # NES_NATIVE165_COMMITTED
        put(receiver + rx["generation"], "H", gen)
        put(video + video_layout["generation"], "H", gen)
        put(video + video_layout["hofs"] + 224, "H", gen)
        put(video + video_layout["vofs"] + 224, "H", gen // 8)
        put(resident + resident_layout["map_upload"], "Q", (1 << (gen % 64)) | 1)
        assert m.call("nes_runtime165_step", session) == 1, gen
    expected_queries = MAX_FRAME + 2 if case == "neutral" else MAX_FRAME + 1
    assert queries == list(range(expected_queries if armed else 0))
    assert retire == list(range(MAX_FRAME + 2))
    data = bytes(u.mem_read(m.sym["ptrcache"], DM61_BYTES + TRAFFIC.size))
    assert HEADER.unpack_from(data)[2:6] == (armed, rom, serial, crc)
    if not armed:
        assert not any(data[24:]), "disabled recorder touched the sample buffer"
    elif case == "neutral":
        # Row zero holds the latest pre-trigger sample. It must not start the window.
        assert not any(data[24:32]) and not any(data[32 + 22:])
    return data, len(queries)


def validate(report):
    traffic = report["traffic_dq41"]
    assert traffic["ack_intervals"] == MAX_FRAME - 1
    assert traffic["ack_span_cycles"] == (MAX_FRAME - 1) * FRAME_CYCLES
    tail = sum(1100000 + gen % 3 * 100000 for gen in range(2, MAX_FRAME + 1))
    assert traffic["commit_to_ack_cycles"] == dict(total=tail, peak=1300000)
    assert traffic["previous_ack_to_commit_cycles"] == dict(
        total=(MAX_FRAME - 1) * FRAME_CYCLES - tail, peak=FRAME_CYCLES - 1100000)
    assert traffic["map_upload_bits"] == 2 * (MAX_FRAME - 1) - 1
    for op, count in OP_BYTES.items():
        assert traffic["spi"][op] == dict(calls=MAX_FRAME - 1, bytes=(MAX_FRAME - 1) * count)
    assert traffic["shows_at_or_after_window_end"] > 0
    assert report["show"]["count"] == report["final_ack"]["count"] == 85


def reject(measure, data, slot, reason):
    try:
        measure(data, expected_identity=IDENTITY[slot])
    except ValueError as exc:
        if reason and reason not in str(exc):
            raise
    else:
        raise AssertionError(f"accepted invalid slot {slot} recording")


def main():
    args = arguments(__doc__)
    if args.edition in (1432, 1433, 1434, 1435, 1436, 1437):
        from metrics_fps1432 import measure
    else:
        measure = measure1431
    images, _ = inputs(args.downloads)
    card = make_card(args, "debug", images)
    results = {}
    for slot in SELECTED:
        data, queries = record(args, card, images, slot)
        if not queries:
            results[slot] = dict(queries=0, disabled=True, empty_after_identity=True)
            continue
        report = measure(data, expected_identity=IDENTITY[slot])
        validate(report)
        masks = [row["direction_mask"] for row in report["route"]["direction_runs"]]
        assert masks == ([2, 4] if slot == 1 else [8, 1])
        reject(measure, data, 3 - slot, None)
        results[slot] = dict(queries=queries, direction_masks=masks, show=report["show"]["count"],
                             final_ack=report["final_ack"]["count"], traffic_dq41=report["traffic_dq41"])
    tested = 2 if args.edition in (1432, 1433, 1434, 1435, 1436, 1437) else 1
    invalid, _ = record(args, card, images, tested, "bad_commit")
    reject(measure, invalid, tested, "1 invalid DWT or commit intervals")
    neutral, _ = record(args, card, images, tested, "neutral")
    reject(measure, neutral, tested, None)
    print(json.dumps(dict(edition=args.edition, linked_restore=True, modeled_frame_receipts=True,
                          slots=results, mixed_identity_rejected=True, invalid_commit_rejected=True,
                          neutral_did_not_trigger=True), indent=2))


if __name__ == "__main__":
    main()
