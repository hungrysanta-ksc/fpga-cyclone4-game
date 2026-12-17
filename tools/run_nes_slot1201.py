"""Build the 1201 same-frame BG slot memo against the 1200 raw planner."""
import argparse
import shutil
from pathlib import Path

from run_nes_bridge1200 import PROBES, build, run
from stage_nes_bridge1200 import stage


def prepare(work, last_slot=False):
    ref = PROBES / "nes-tail1199-raw01"
    src = work / "source"
    src.mkdir(parents=True)
    for path in ref.iterdir():
        if path.suffix in (".c", ".h", ".inc", ".s", ".a") or path.name in (
            "plans.bin", "videos.bin", "events.json", "warm-wire.bin"
        ):
            shutil.copyfile(path, src / path.name)

    planner = src / "nes_planner211.c"
    text = planner.read_text()
    start = text.index("  if(!tile(s,cell&8191,1))")
    end = text.index("  unsigned column=", start)
    fallback = text[start:end].replace("unsigned slot=nes_resident211_slot", "slot=nes_resident211_slot")
    block = """  unsigned tag = cell & 8191;
  unsigned index = tag & 63;
  unsigned ordinary_cell = ((exceptional >> x) & 1) == 0;
  unsigned slot;
  /* Slot zero is reserved. A matching nonzero entry was validated and
   * assigned by the ordinary path in this frame. Used slots are pinned. */
  uint32_t entry = ordinary_slots[index];
  if (ordinary_cell && entry != 0 && (entry >> 10) == tag) {
      slot = entry & 1023;
  } else {
""" + "\n".join("  " + line for line in fallback.splitlines()) + """
      if (ordinary_cell)
          ordinary_slots[index] = (tag << 10) | slot;
  }
"""
    text = text[:start] + block + text[end:]
    marker = " for(unsigned g=0;g<groups;g++){\n  uint64_t exceptional=0;"
    assert text.count(marker) == 1
    text = text.replace(marker, " uint32_t ordinary_slots[64] = {0};\n" + marker)
    if last_slot:
        text = text.replace("ordinary_slots[64] = {0}", "last_ordinary = 0")
        text = text.replace("  unsigned index = tag & 63;\n", "").replace("ordinary_slots[index]", "last_ordinary")
    planner.write_text(text)
    # An exact hit returns before ordinary() can affect slot selection.
    resident = src / "nes_resident211.c"
    text = resident.read_text()
    marker = " bool retain=ordinary(q);"
    dest = " if(exact_slot!=stop)return exact_slot;"
    assert text.count(marker) == text.count(dest) == 1
    resident.write_text(text.replace(marker + "\n", "").replace(dest, dest + "\n" + marker))

    run(src, work / "arm")
    stage(ref, work / "arm")
    build(src, work / "recover", recovery=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--last-slot", action="store_true", help="Compare a single cached tag and slot")
    args = parser.parse_args()
    prepare(args.work.resolve(), args.last_slot)
