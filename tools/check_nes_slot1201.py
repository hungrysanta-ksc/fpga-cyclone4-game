"""Compare every selected slot, and profile uninstrumented M4 lookup paths."""
import argparse
import collections
import json
import struct
from pathlib import Path

from run_nes_bridge1200 import EarlyOracle, PROBES, attach, build
from elftools.elf.elffile import ELFFile
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_SP




def symbols(elf):
    with elf.open("rb") as src:
        return {s.name: s["st_value"] for s in ELFFile(src).get_section_by_name(".symtab").iter_symbols()}


def audit_source(src, out):
    out.mkdir()
    for path in src.iterdir():
        if path.suffix in (".c", ".h", ".inc", ".s", ".a"):
            (out / path.name).write_bytes(path.read_bytes())
    path = out / "nes_planner211.c"
    text = path.read_text()
    # 32 groups x 33 BG entries, up to 128 OBJ descriptors, plus slot zero.
    text = text.replace("static unsigned column225", """static unsigned audit_count;
volatile unsigned audit_fast;
volatile unsigned short audit_slots[1185];
static void audit_slot(unsigned kind, unsigned slot) {
    if (audit_count >= 1185) __builtin_trap();
    audit_slots[audit_count++] = (kind << 10) | slot;
}
static unsigned column225""")
    for anchor, insert in (
        ("  if(nes_resident211_slot(resident,p,0,&q)!=0)return fail(p,14);}",
         "audit_count=0; audit_fast=0; audit_slot(2,0);"),
        ("  unsigned column=(column225", "audit_slot(0,slot);"),
        ("   unsigned o=p->objects++*4;", "audit_slot(1,slot);"),
    ):
        assert text.count(anchor) == 1
        text = text.replace(anchor, anchor + "\n " + insert if anchor.endswith(";}") else insert + "\n" + anchor)
    text = text.replace("slot = entry & 1023;", "slot = entry & 1023; audit_fast++;")
    path.write_text(text)


def attach_profiler(arm, sym):
    """Count instructions executed inside each original slot call up to first output."""
    totals = collections.defaultdict(lambda: [0, 0])
    state = {"active": False, "resume": None, "find_return": None, "done": False}

    def finish():
        if state["active"]:
            total = totals[state["path"]]
            total[0] += 1
            total[1] += state["cost"]
            state["active"] = False

    def hook(uc, pc, size, data):
        if state["done"]:
            return
        if pc == (sym["io259"] & ~1) or (pc == (sym["trace259"] & ~1) and uc.reg_read(UC_ARM_REG_R0) == 2):
            finish()
            state["done"] = True
            return
        if pc == state["resume"]:
            finish()
            state["resume"] = None
        if pc == (sym["nes_resident211_slot"] & ~1):
            assert not state["active"]
            state.update(active=True, cost=0, path="allocate", resume=uc.reg_read(UC_ARM_REG_LR) & ~1)
        if not state["active"]:
            return
        if pc == state["find_return"]:
            if uc.reg_read(UC_ARM_REG_R0) != state["limit"]:
                state["path"] = state["lookup"]
            state["find_return"] = None
        if pc == (sym["find221"] & ~1):
            kind, used, first, limit = struct.unpack("<4I", uc.mem_read(uc.reg_read(UC_ARM_REG_SP), 16))
            assert kind in (0, 1) and used in (0, 1) and first < limit <= 1024
            state.update(find_return=uc.reg_read(UC_ARM_REG_LR) & ~1,
                         lookup="current" if used else "retained", limit=limit)
        state["cost"] += 1

    arm.uc.hook_add(UC_HOOK_CODE, hook, begin=0x08100000, end=0x0810ffff)
    return totals


def run(work, name, traced):
    ref = PROBES / "nes-tail1199-raw01"
    binary = PROBES / "nes-bridge1200/raw02" if name == "base" else work / "arm"
    if traced:
        src = ref if name == "base" else work / "source"
        generated = work / ("audit-src-" + name)
        audit_source(src, generated)
        binary = work / ("audit-" + name)
        build(generated, binary)
    sym = symbols(binary / "output.elf")
    arm = EarlyOracle(PROBES / "nes-input1195/linked-arm01", PROBES / "nes-board1194/late08/blocks0.txt",
                      build=False, production=PROBES / "nes-input1195/link01/candidate/image.elf",
                      capture_profile=PROBES / "nes-bridge1200/raw-rtl/capture-ready0.txt")
    attach(arm, ref, binary)
    log = PROBES / "nes-bridge1200/exact-raw/phase1/arm-timeline.jsonl"
    trace = bytearray()
    by_gen = {}
    for line in log.read_text().splitlines():
        request = json.loads(line)["request"]
        gen = request["gen"]
        if gen == 976:
            break
        if gen == 975 and not traced:
            profile = attach_profiler(arm, sym)
        arm.request(request)
        if traced:
            count = int.from_bytes(arm.uc.mem_read(sym["audit_count"], 4), "little")
            fast = int.from_bytes(arm.uc.mem_read(sym["audit_fast"], 4), "little")
            assert 1 <= count <= 1185
            by_gen[gen] = [count, fast]
            trace += struct.pack("<HH", gen, count) + arm.uc.mem_read(sym["audit_slots"], count * 2)
    if traced:
        (work / (name + "-slots.bin")).write_bytes(trace)
    result = by_gen if traced else profile
    (work / (name + ("-calls" if traced else "-profile") + ".json")).write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("name", choices=("base", "candidate"))
    p.add_argument("--slot-trace", action="store_true")
    args = p.parse_args()
    run(args.work.resolve(), args.name, args.slot_trace)
