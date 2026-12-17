# SPDX-License-Identifier: MIT
"""Compare linked receiver work for each 975 block with identical input and previous display."""
import argparse
from collections import Counter
import json
from pathlib import Path

from nes_delta231 import sha
from profile_nes_input1194 import Profile, symbols
from run_nes_input_arm1192 import REGS, UC_ARM_REG_LR
from elftools.elf.elffile import ELFFile


class BlockCosts(Profile):
    def request(self, req):
        self.received = {}
        self.checked = {}
        self.declaration_return = None
        self.declaration_instructions = 0
        return super().request(req)

    def count(self, uc, addr, size, userdata):
        if self.declaration_return == addr:
            self.declaration_instructions += self.insns - self.declaration_entry
            self.declaration_return = None
        if (addr == (self.symbols["logical_record"] & ~1) and
                uc.reg_read(REGS[1]) == 7 and uc.reg_read(REGS[3]) == 5):
            self.declaration_entry = self.insns
            self.declaration_return = uc.reg_read(UC_ARM_REG_LR) & ~1
        super().count(uc, addr, size, userdata)

    def transfer(self, uc, addr, size, userdata):
        op = uc.mem_read(uc.reg_read(REGS[1]), 1)[0]
        index = self.index
        if op == 0xd2:
            self.checked[index] = (self.insns, self.now())
        super().transfer(uc, addr, size, userdata)
        if op == 0xd1:
            self.received[index] = (self.insns, self.now())


def image_resources(elf):
    firmware = elf.parent / "firmware.stm"
    usage = elf.parent / "nes_native165.su"
    with elf.open("rb") as handle:
        image = ELFFile(handle)
        sections = {s.name: s.data_size for s in image.iter_sections()
                    if s.name in (".text", ".data", ".bss", ".noinit")}
    stack = {}
    for line in usage.read_text().splitlines():
        name, count, how = line.split("\t")
        assert how == "static"
        stack[name.rsplit(":", 1)[1]] = int(count)
    return dict(elf_sha256=sha(elf), firmware_sha256=sha(firmware), firmware_bytes=firmware.stat().st_size,
                flash_free_bytes=212992-firmware.stat().st_size,
                ELF_sections_bytes=sections, compiler_stack_bytes_by_routine=stack,
                compiler_stack_report_sha256=sha(usage))


def measure(elf, wrapper, offers, backlog, row, control):
    cpu = BlockCosts(wrapper, backlog, production=elf, capture_profile=offers)
    reply = cpu.request(row["request"])
    if control:
        assert cpu.trace == row["wire"] and reply == row["reply"]
    assert cpu.received.keys() == cpu.checked.keys() == set(range(len(cpu.data[975])))
    blocks = []
    for index in range(len(cpu.data[975])):
        first, first_master = cpu.received[index]
        last, last_master = cpu.checked[index]
        instructions, ticks = last - first, last_master - first_master
        assert abs(ticks - instructions * 3 * 21477272 / 84000000) < 1
        blocks.append(dict(ordinal=index, D1_payload_bytes=len(cpu.data[975][index]),
                           instructions=instructions, D1_end_to_D2_start_master=ticks,
                           D1_end=first_master, D2_start=last_master))
    involved = {a for key in cpu.tally for a in key}
    paths, _ = symbols(elf, involved)
    attribution = Counter()
    for (pc, caller), count in cpu.tally.items():
        chain = " / ".join(paths[pc]) or "unresolved"
        if "intern" in paths[pc]:
            chain += " from " + " / ".join(paths[caller])
        attribution[chain] += count
    assert sum(attribution.values()) == blocks[14]["instructions"]
    return dict(blocks=blocks, ordinal14_by_function=dict(attribution.most_common()),
                COMMIT_D2=reply["commit_d2"], old_display_EA=reply["ea"],
                declaration_instructions=cpu.declaration_instructions,
                first_ready=reply["first_ready"], first_D1=reply["first_input"])


class EarliestDeclaration(BlockCosts):
    """Relax all prior map service. Only the E005-and-later suffix is timed."""
    def transfer(self, uc, addr, size, userdata):
        if self.index == 12 and uc.mem_read(uc.reg_read(REGS[1]), 1)[0] == 0xd1:
            assert self.blocks[12][:2] == b"\xe0\x05"
            self.ready = self.capture + self.earliest[self.gen][12]
            self.start -= self.now() - self.ready
        super().transfer(uc, addr, size, userdata)


def suffix_bound(image, wrapper, offers, backlog, phase_dir):
    trace = phase_dir / "arm-timeline.jsonl"
    rows = [json.loads(line) for line in trace.read_text().splitlines()]
    row, = [r for r in rows if r["request"]["gen"] == 975]
    actual = measure(image, wrapper, offers, backlog, row, True)
    relaxed = EarliestDeclaration(wrapper, backlog, production=image, capture_profile=offers)
    reply = relaxed.request(row["request"])
    def suffix(wire):
        start = next(i for i, t in enumerate(wire) if t[0] == "D1" and t[3] == 12)
        return wire[start:]
    before, after = suffix(row["wire"]), suffix(relaxed.trace)
    shift = before[0][1] - after[0][1]
    assert before == [[op, a+shift, b+shift, i, n] for op,a,b,i,n in after]

    # Independent lower bound even allowing free inter-transfer CPU and all
    # discretionary D0 polls to vanish. Keep five D1/D2s, their four intervening
    # confirmed D0s, D3 and its status D0. No final D0 is billed to COMMIT D2.
    blocks = actual["blocks"][12:]
    assert len(blocks) == 5
    transfers = [b["D1_payload_bytes"]+3 for b in blocks] + [8]*11
    bus_cycles = sum(((2400+n*3072)*84+999)//1000 for n in transfers)
    instructions = sum(b["instructions"] for b in blocks)
    waived = sum(n for k,n in actual["ordinal14_by_function"].items() if "logical_record" in k)
    kept = instructions - waived - actual["declaration_instructions"]
    earliest = relaxed.earliest[975][12]
    capture = row["request"]["capture"]
    floor = earliest + (bus_cycles + 3*kept)*21477272//84000000
    return dict(trace_sha256=sha(trace), E005_first_board_offer_from_capture=earliest,
                E005_actual_D1_from_capture=before[0][1]-capture,
                actual_COMMIT_D2_from_capture=actual["COMMIT_D2"]-capture,
                ideal_E005_suffix_COMMIT_D2_from_capture=reply["commit_d2"]-capture,
                identical_suffix_advance_master=shift, identical_suffix_transactions=len(before),
                postmap_D1_wire_lengths=transfers[:5], mandatory_8B_transactions=11,
                mandatory_wire_ARM_cycles=bus_cycles,
                postmap_D1_to_D2_instructions=instructions,
                entire_E005_declaration_instructions_waived=actual["declaration_instructions"],
                entire_ordinal14_logical_record_including_OBJ_instructions_waived=waived,
                retained_postmap_instructions=kept, relaxed_COMMIT_lower_bound_from_capture=floor,
                relaxed_advancement_ceiling_master=actual["COMMIT_D2"]-capture-floor)


def report(root, display_dir=None):
    probes = root / "probes"
    baseline = probes / "nes-input1194"
    candidate = probes / "nes-input1195"
    versions = {"1194": (baseline / "link02/candidate/image.elf", baseline / "linked-arm02"),
                "1195": (candidate / "link01/candidate/image.elf", candidate / "linked-arm01")}
    offers = probes / "nes-board1194/early08/capture-ready0.txt"
    backlog = probes / "nes-board1194/late08/blocks0.txt"
    result = dict(scope="Linked Cortex-M4 instruction counts. Identical archived 975 request clocks, wire bytes and board service. CPI=3 at 84 MHz, modeled SPI. These isolated frame requests do not establish whole-display timing.",
                  ready_sha256=sha(offers), backlog_sha256=sha(backlog),
                  wire_sha256=sha(offers.parent / "d1.hex"), builds={})
    for label, (image, wrapper) in versions.items():
        result["builds"][label] = dict(image_resources(image), wrapper_sha256=sha(wrapper / "borrow.elf"))
    for phase in ("phase1", "phase2"):
        trace = probes / "nes-consumer1194/candidatepaired03" / phase / "arm-timeline.jsonl"
        rows = [json.loads(line) for line in trace.read_text().splitlines()]
        row, = [r for r in rows if r["request"]["gen"] == 975]
        phase_result = dict(source_request_sha256=sha(trace), request=row["request"])
        for label, (image, wrapper) in versions.items():
            phase_result[label] = measure(image, wrapper, offers, backlog, row, label == "1194")
        before, after = phase_result["1194"], phase_result["1195"]
        phase_result["COMMIT_D2_gain_master"] = before["COMMIT_D2"] - after["COMMIT_D2"]
        phase_result["instruction_delta_by_ordinal"] = [
            b["instructions"] - a["instructions"] for a, b in zip(before["blocks"], after["blocks"])]
        if display_dir:
            phase_result["map_only_opportunity"] = suffix_bound(*versions["1195"], offers, backlog, display_dir/phase)
        result[phase] = phase_result
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--display-dir", type=Path, help="Coupled 1195 output for the remaining-map bound")
    args = parser.parse_args()
    data = report(Path(__file__).resolve().parents[2], args.display_dir)
    args.out.write_bytes((json.dumps(data, indent=2) + "\n").encode())
    for phase in ("phase1", "phase2"):
        print(phase, data[phase]["COMMIT_D2_gain_master"], data[phase]["instruction_delta_by_ordinal"])
