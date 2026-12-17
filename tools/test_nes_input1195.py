# SPDX-License-Identifier: MIT
"""Compare linked receivers with recorded input and independent slot-order fixtures."""
import argparse
import binascii
import hashlib
import json
import struct
from collections import Counter
from pathlib import Path

from nes_delta231 import BASE, sha
from nes_input_oracle1194 import EarlyOracle
from run_nes_input_arm1192 import RECEIVER, SPI, Receiver
from test_nes_input1194 import layout, literal, read_blocks, record


CONTROL = BASE / "probes/nes-input1194/link02/candidate/image.elf"
CANDIDATE = BASE / "probes/nes-input1195/link01/candidate/image.elf"
WRAPPER = BASE / "probes/nes-input1195/linked-arm01"
WIRE = BASE / "probes/nes-board1194/early08/d1.hex"
WIRE_HASH = "427ac17f4cc7d840d473cba38971889a0c2a9ecc1546423464b85ddd909b7494"


def reset(cpu):
    cpu.call("nes_native165_reset", [RECEIVER])


def field(cpu, offsets, name, fmt):
    data = cpu.uc.mem_read(RECEIVER + offsets[name], struct.calcsize("<" + fmt))
    return struct.unpack("<" + fmt, data)


def compressed(start, words):
    """Emit a legal literal command, with optional trailing distance-one copy."""
    end = len(words)
    repeat = 0
    while repeat < min(32, end-1) and words[end-repeat-2] == words[-1]:
        repeat += 1
    raw = struct.pack("<" + "H"*end, *words)
    literal_count = end - repeat
    body = bytes([literal_count-1]) + raw[:2*literal_count]
    if repeat:
        body += bytes([0x80 | (repeat-1)])
    return struct.pack(">5H", 0xffff, 1, start, end, binascii.crc_hqx(raw, 0xffff)) + body


def obj_word(tag):
    return (tag & 8191) | ((tag >> 13) << 49) | (255 << 38)


def geometry(words, exceptions, objects, literals=False):
    assert len(words) % 33 == 0
    groups = len(words) // 33
    header = ((0x2234 << 48) | (groups << 42) | (1 << 36) | (224 << 28)
              | (len(objects) << 20) | (len(exceptions) << 12))
    parts = [record(0, 0x2237 << 48)]
    split = 4 if literals else len(words)
    for start in range(0, split, 48):
        parts.append(compressed(start, words[start:min(split, start+48)]))
    if literals:
        if literals == "interleaved":
            parts.append(literal(split, words[split:split+4]))
            split += 4
            parts.append(compressed(split, words[split:split+4]))
            split += 4
        for start in range(split, len(words), 4):
            parts.append(literal(start, words[start:start+4]))
    parts.append(record(5, header))
    parts.extend([record(0x1907, 0)] * 28)  # 224 row selectors
    for i, tag in enumerate(objects):
        parts.append(struct.pack(">HH", 0x4000+i, 1) + obj_word(tag).to_bytes(7, "big"))
    for i, tag in enumerate(exceptions):
        parts.append(struct.pack(">HH", 0x6000+i, 1) + ((tag << 19) | i).to_bytes(5, "big"))
    parts.append(record(0x1cdf, 0))  # 224 incrementing raster records
    parts.extend([record(0x1d07, 0)] * 4)  # one complete palette
    count = len(words) + 224 + len(objects) + len(exceptions) + 224 + 32
    parts.extend([record(4, count << 16), record(1, count << 16), record(3, 0)])
    return parts


def expected(words, exceptions, objects):
    order = list(dict.fromkeys([*exceptions, *(w & 0x3fff for w in words), *objects]))
    ids = {tag: i for i, tag in enumerate(order)}
    usage = bytearray(128)
    for tags, kind in ((exceptions, 1), ([w & 0x3fff for w in words], 1), (objects, 2)):
        for tag in tags:
            slot = ids[tag]
            usage[slot // 4] |= kind << (2 * (slot % 4))
    complete = [base for base in {tag & ~7 for tag in objects}
                if all(t in objects for t in range(base, base+8))]
    return {
        "ntiles": len(order), "physical": order, "usage": list(usage),
        "maps": [(w & 0xc000) | ids[w & 0x3fff] for w in words],
        "objects": [(obj_word(t) & 0x1ffffffffe000) | ids[t] for t in objects],
        "exceptions": [(ids[t] << 19) | i for i, t in enumerate(exceptions)],
        "obj_page_plus_one964": min(complete) + 1 if complete else 0,
    }


def verify_fields(cpu, offsets, oracle):
    for name, fmt in (("ntiles", "H"), ("physical", "H"), ("usage", "B"), ("maps", "H"),
                      ("objects", "Q"), ("exceptions", "I"), ("obj_page_plus_one964", "H")):
        value = oracle[name]
        values = value if isinstance(value, list) else [value]
        assert list(field(cpu, offsets, name, fmt * len(values))) == values, name


def slot_cases():
    # Collision in the linked 1024-entry multiplicative directory.
    collide = [t for t in range(16384) if (((t*0x9e3779b1) & 0xffffffff) >> 22) == 0][:3]
    assert len(collide) == 3
    mixed = [0x8000 | collide[i % 3] for i in range(23)] + [0xc000 | collide[1]]*10
    pages = [*reversed(range(0x2100, 0x2108)), *range(0x180, 0x188), collide[0], collide[0]]
    return [
        ("map_first_OBJ_alias_page_order", mixed, [], pages, False, True),
        ("exception_first_alias_hash_collision", mixed, [collide[2], 790, collide[0], 790], pages, False, True),
        ("compressed_then_padded_literal", mixed, [], pages, True, True),
        ("compressed_then_padded_literal_exception", mixed, [790, collide[0]], pages, True, True),
        ("literal_between_extents", mixed, [], pages, "interleaved", True),
        ("literal_between_extents_exception", mixed, [790, collide[2]], pages, "interleaved", True),
        ("512_map_slots_last_OBJ_alias", list(range(512)) + [7]*16, [], [511, 0], False, True),
        ("512_with_exception_and_OBJ", list(range(510)) + [0]*18, [700, 700], [701, 0], False, True),
        ("513th_slot_MAP", list(range(513)) + [0]*15, [], [], False, False),
        ("513th_slot_exception_then_MAP", list(range(512)) + [7]*16, [700], [9], False, False),
        ("513th_slot_OBJ", list(range(510)) + [0]*18, [700], [701, 702], False, False),
    ]


def slot_fixtures(cpus, offsets):
    results = {}
    for name, words, exceptions, objects, literals, valid in slot_cases():
        blocks = geometry(words, exceptions, objects, literals)
        runs = []
        for cpu in cpus:
            reset(cpu)
            cpu.token = 65530
            cpu.gen = 905
            cpu.index = 0
            cpu.prepared = cpu.retired = False
            cpu.spoil = None
            cpu.blocks = blocks
            for i in range(len(blocks)-1):
                if not cpu.poll():
                    assert cpu.index == i and all(e["op"] not in ("D2", "D3") for e in cpu.events)
                    break
            if valid:
                assert cpu.index == len(blocks)-1, (name, cpu.index)
                cpu.retired = True
                assert cpu.call("nes_native165_prepare", [RECEIVER, 1, SPI | 1, 0]) == 1
                assert cpu.prepared and cpu.poll() and cpu.index == len(blocks)
                verify_fields(cpu, offsets, expected(words, exceptions, objects))
            else:
                assert cpu.index < len(blocks)-1 and field(cpu, offsets, "error", "B") == (34,), name
                assert cpu.call("nes_native165_prepare", [RECEIVER, 1, SPI | 1, 0]) == 0
                assert not cpu.prepared and not cpu.events
            runs.append(cpu.index)
        results[name] = {"accepted": valid, "popped_blocks_control_candidate": runs}
    return results


def exception_cost(control, candidate, wire):
    assert sha(wire) == WIRE_HASH
    frames = read_blocks(wire)
    assert sorted(frames) == list(range(905, 976))
    counts = Counter()
    for gen, blocks in frames.items():
        declarations = [b for b in blocks if b[:2] == b"\xe0\x05"]
        assert len(declarations) == 1
        declaration = declarations[0]
        assert len(declaration) >= 12 and int.from_bytes(declaration[2:4], "big") == gen-904
        counts[(int.from_bytes(declaration[4:12], "big") >> 12) & 255] += 1

    measurements = {}
    selected = {"exception_first_alias_hash_collision", "512_with_exception_and_OBJ"}
    for name, words, exceptions, objects, literals, valid in slot_cases():
        if name not in selected:
            continue
        assert valid and exceptions
        blocks = geometry(words, exceptions, objects, literals)
        declare = next(i for i, b in enumerate(blocks) if b[:2] == b"\xe0\x05")
        meta_end = next(i for i, b in enumerate(blocks) if b[:2] == b"\xe0\x04")
        fixture = dict(
            map_words=len(words), exception_records=len(exceptions), object_records=len(objects),
            D1_blocks=len(blocks), E005_index=declare, META_END_index=meta_end,
            D1_sha256_length_BE16_then_payload=hashlib.sha256(b"".join(
                len(b).to_bytes(2, "big")+b for b in blocks)).hexdigest())
        for label, elf in (("control", control), ("candidate", candidate)):
            cpu = Receiver(elf)
            reset(cpu)
            cpu.token = 65530
            measured = cpu.measure(905, blocks)
            rows = measured["blocks"]
            assert [r["index"] for r in rows if r["kind"] == "data"] == list(range(len(blocks)-1))
            insns = [r["end_i"] for r in rows]
            costs = dict(
                before_E005=sum(insns[:declare]), E005=insns[declare],
                after_E005_before_META_END=sum(insns[declare+1:meta_end]), META_END=insns[meta_end],
                after_META_END_through_consumed=sum(insns[meta_end+1:])+measured["consume_i"])
            costs["total"] = sum(costs.values())
            fixture[label] = costs
        fixture["delta"] = {k: v-fixture["control"][k] for k, v in fixture["candidate"].items()}
        measurements[name] = fixture
    assert set(measurements) == selected
    return dict(
        scope="Linked Cortex-M4 instructions per new receiver, first poll through consumed. Reset, SPI callback instructions and bus time are excluded.",
        first_token=65530, recorded_E005_exception_count_histogram=dict(sorted(counts.items())),
        directed_fixtures=measurements)


def fault_guards(cpu, size, offsets, blocks):
    cpu.spoil = None
    def init():
        reset(cpu)
        cpu.token = cpu.index = 0
        cpu.gen = 905
        cpu.prepared = cpu.retired = False
        cpu.blocks = blocks.copy()

    def snapshot():
        return bytes(cpu.uc.mem_read(RECEIVER, size))

    init()
    cpu.measure(905, blocks)
    cold = snapshot()
    last_map = max(i for i, b in enumerate(blocks) if b.startswith(b"\xff\xff"))
    results = {}
    for fault, index in (("first_inner", 0), ("last_inner", last_map),
                         ("last_map_outer", last_map), ("metadata_outer", len(blocks)-3)):
        init()
        for _ in range(index):
            assert cpu.poll()
        def slots():
            # Includes physical tags, usage and the still-live directory.
            start, end = offsets["physical"], offsets["generation"]
            return (field(cpu, offsets, "ntiles", "H"),
                    bytes(cpu.uc.mem_read(RECEIVER + start, end-start)))
        before = slots()
        if fault.endswith("inner"):
            body = bytearray(cpu.blocks[index])
            start = 12 if index == 0 else 0
            assert body[start:start+2] == b"\xff\xff"
            body[start+8] ^= 1
            cpu.blocks[index] = bytes(body)
        else:
            cpu.spoil = "crc"
        assert not cpu.poll() and cpu.index == index
        ops = [e["op"] for e in cpu.events]
        assert "D1" in ops and "D2" not in ops and "D3" not in ops
        error = field(cpu, offsets, "error", "B")[0]
        assert error == (36 if fault.endswith("inner") else 23)
        assert slots() == before
        assert not cpu.call("nes_native165_prepare", [RECEIVER, 1, SPI | 1, 0])
        assert not cpu.prepared and not cpu.events
        cpu.spoil = None
        init()
        cpu.measure(905, blocks)
        assert snapshot() == cold
        results[fault] = {"D1_index": index, "receiver_error": error,
                          "slot_storage_unchanged": True, "cold_replay_equal": True}
    # Cancel on the wire after real provisional entries exist; the next BEGIN
    # must discard their IDs while continuing the acknowledged token sequence.
    init()
    cpu.blocks = [*blocks[:3], record(2, 6), *blocks]
    for i in range(4):
        assert cpu.poll()
    assert cpu.index == cpu.token == 4
    assert field(cpu, offsets, "state", "B") == (0,)
    assert not cpu.call("nes_native165_prepare", [RECEIVER, 1, SPI | 1, 0])
    cpu.measure(905, blocks)
    restarted = snapshot()
    init()
    cpu.token = 4
    cpu.measure(905, blocks)
    assert snapshot() == restarted
    results["abort_after_3_D2"] = {"first_new_token": 4, "cold_replay_equal": True}
    return results


def runtime_stop(elf, wrapper, wire, size, offsets):
    ready = wire.with_name("capture-ready0.txt")
    late = BASE / "probes/nes-board1194/late08/blocks0.txt"
    cpu = EarlyOracle(wrapper, late, production=elf, capture_profile=ready)
    request = dict(gen=975, start=1000, ack=370000, capture=310000, borrow=True)
    valid = cpu.request(request)
    clean_state = bytes(cpu.uc.mem_read(RECEIVER, size))
    clean_wire = list(cpu.trace)
    failed = cpu.request(dict(request, fault="stop"))
    assert cpu.index == 3 and failed["counts"]["D2"] == 3
    assert not any(op in failed["counts"] for op in ("D3", "EA"))
    assert failed["commit_d2"] is None and not cpu.prepared
    tentative = field(cpu, offsets, "ntiles", "H")[0]
    again = cpu.request(request)  # Explicit cold receiver reset and rearm of the prior context.
    def transactions(wire_trace):
        return [(op, index, length) for op, _, _, index, length in wire_trace]
    assert transactions(cpu.trace) == transactions(clean_wire)
    assert bytes(cpu.uc.mem_read(RECEIVER, size)) == clean_state
    return dict(source_ready_sha256=sha(ready), late_queue_sha256=sha(late),
                wrapper_sha256=sha(wrapper / "borrow.elf"), generation=975, stopped_after_D2=3,
                provisional_slots_at_STOP=tentative, D3_at_STOP=False, EA_at_STOP=False,
                cold_state_equal=True, cold_SPI_commands_indices_lengths_equal=True,
                complete_SPI_commands=len(clean_wire),
                initial_commit_master=valid["commit_d2"], restarted_commit_master=again["commit_d2"])


def run(control, candidate, wire, wrapper):
    assert sha(wire) == WIRE_HASH
    data = read_blocks(wire)
    assert sorted(data) == list(range(905, 976))
    size, offsets = layout(control)
    assert (size, offsets) == layout(candidate)
    cpus = [Receiver(control), Receiver(candidate)]
    for cpu in cpus:
        reset(cpu)
    digest = hashlib.sha256()
    for gen, blocks in sorted(data.items()):
        states = []
        for cpu in cpus:
            cpu.measure(gen, blocks)
            states.append(bytes(cpu.uc.mem_read(RECEIVER, size)))
        assert states[0] == states[1], (gen, [i for i,(a,b) in enumerate(zip(*states)) if a != b][:20])
        digest.update(states[1])
    slots = slot_fixtures(cpus, offsets)
    faults = [fault_guards(cpu, size, offsets, data[905]) for cpu in cpus]
    assert faults[0] == faults[1]
    stop = runtime_stop(candidate, wrapper, wire, size, offsets)
    return dict(scope="Linked Cortex-M4 receiver under Unicorn. SPI peripheral and runtime service callbacks are modeled.",
                control_sha256=sha(control), candidate_sha256=sha(candidate), wire_sha256=sha(wire),
                frames=len(data), blocks=sum(map(len, data.values())), compared_receiver_bytes=size,
                state_sha256=digest.hexdigest(), slots=slots, fault_guards=faults[1], runtime_STOP=stop)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--control", type=Path, default=CONTROL)
    parser.add_argument("--candidate", type=Path, default=CANDIDATE)
    parser.add_argument("--wire", type=Path, default=WIRE)
    parser.add_argument("--wrapper", type=Path, default=WRAPPER)
    parser.add_argument("--exception-cost-only", action="store_true",
                        help="Update only the exception measurements in an existing matched guard report.")
    args = parser.parse_args()
    if args.exception_cost_only:
        result = json.loads(args.out.read_text())
        for name in ("control", "candidate", "wire"):
            assert result[name+"_sha256"] == sha(getattr(args, name))
    else:
        result = run(args.control, args.candidate, args.wire, args.wrapper)
    result["exception_cost"] = exception_cost(args.control, args.candidate, args.wire)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    if not args.exception_cost_only:
        print(result["frames"], "frames,", result["blocks"], "blocks,", len(result["slots"]), "slot guards")
    for name, fixture in result["exception_cost"]["directed_fixtures"].items():
        print(name, fixture["control"]["total"], fixture["candidate"]["total"], fixture["delta"]["total"])
