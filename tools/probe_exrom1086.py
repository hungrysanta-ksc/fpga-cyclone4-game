"""Replay a short, full PPU bus interval in each of the four MMC5 examples."""
from pathlib import Path
from zlib import crc32
from probe_mmc1_1063 import ROOT
from probe_surom1085 import CASES, FOLDER, run_script

OUT = ROOT.parent / "probes/nes-exrom1086"
GAMES = ("knight2", "knight3", "danpei2", "jump2")


def games():
    files = {CASES.get(crc32(p.read_bytes())): p for p in FOLDER.glob("*.nes")}
    return {name: files[name] for name in GAMES}


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, path in games().items():
        start = dict(knight2=440, knight3=485).get(name, 310)
        events = run_script(name, path, "exrom1086", OUT, START=start)
        assert events.splitlines()[-1] == f"5 {start+8:x} 0".encode()
        assert b"2 5204 c0" in events
        if name != "jump2":
            image = path.read_bytes()
            base = 16 + 16384 * image[4]
            assert len(image) - base == 1 << 20
            (OUT / (name+".hex")).write_text(image[base:].hex("\n", 1)+"\n")
        print(name, len(events), flush=True)
