# SPDX-License-Identifier: MIT
"""Exercise the linked 1431 ARM DM61/DQ41 recorder with modeled frame receipts."""
import argparse
import json
from pathlib import Path
from struct import pack

from analyze_dq4_movement1061 import DM61_BYTES
from check_ff3_backdrop1046 import layouts
from check_ff3_sd1043 import (
    Machine, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1,
    UC_ARM_REG_R2, UC_ARM_REG_R3, UC_HOOK_CODE, crc8, fat16,
)
from metrics_fps1431 import EXPECTED_IDENTITY, OPCODES, TRAFFIC, measure

DEFAULT_MOTION = Path(__file__).resolve().parents[2] / "probes/nes-window1431/motion"
FRAME_CYCLES = 5418000
DWT = 0xe0001004
MAX_FRAME = 87
OP_BYTES = {op: index + 16 for index, op in enumerate(OPCODES)}


def record(src, invalid_generation=None):
    m = Machine(src, fat16())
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

    rom, slot, serial, crc = EXPECTED_IDENTITY
    put(m.sym["nes_board_id"], "B", 0x84)
    put(local("movement_slot"), "B", slot)
    put(local("movement_save"), "3I", rom, serial, crc)
    m.call("nes_budget210_reset")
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
            page[4] = 0 if not gen else 0x32 if gen < 72 else 0x34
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
            if gen == invalid_generation:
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
    assert queries == list(range(MAX_FRAME + 1)) and retire == list(range(MAX_FRAME + 2))
    return bytes(u.mem_read(m.sym["ptrcache"], DM61_BYTES + TRAFFIC.size))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--motion", type=Path, default=DEFAULT_MOTION)
    args = parser.parse_args()
    src = args.motion / "debug/link/src"
    good = record(src)
    report = measure(good)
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
    invalid = record(src, invalid_generation=10)
    try:
        measure(invalid)
    except ValueError as exc:
        assert "1 invalid DWT or commit intervals" in str(exc)
    else:
        raise AssertionError("accepted a mismatched source COMMIT generation")
    print(json.dumps(dict(linked_arm=True, modeled_frame_receipts=True,
                          show=report["show"]["count"], final_ack=report["final_ack"]["count"],
                          traffic_dq41=traffic, invalid_commit_rejected=True), indent=2))


if __name__ == "__main__":
    main()
