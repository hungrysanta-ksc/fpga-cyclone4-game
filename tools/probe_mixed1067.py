"""Capture actual cartridge writes and distinguish CHR ROM and RAM in the PPU oracle."""
import json
import os
import subprocess
import tempfile
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zlib import crc32

from probe_mmc1_1063 import MESEN, ROOT

OUT = ROOT.parent / "probes/nes-mixed1067"
CASES = {
    191: ("Mother (J-K_v1.3_261124).nes", 0xa07c8dab),
    192: ("Metal Max (K1.0)(rel.killamax).nes", 0x5bf40aac),
    4: ("Tetris Flash (J).nes", 0xfa4e78d1),
    1: ("Tetris 2 + Bombliss (J).nes", 0x150908e5),
}


def main(cases=CASES, output=OUT):
    output.mkdir(parents=True, exist_ok=True)
    report = {}
    for mapper, (name, expected) in cases.items():
        rom = Path.home() / "Downloads/test" / name
        image = rom.read_bytes()
        assert crc32(image) == expected
        if mapper in (191,192):
            pattern = image[16+image[4]*16384:]
            assert len(pattern) == image[5]*8192
            (output/f"chr-{mapper}.hex").write_text(pattern.hex(" ",1))
        with tempfile.TemporaryDirectory(prefix="nes-compat-") as tmp:
            work = Path(tmp)
            script = (ROOT / "tests/nes-functional/cart1056.lua").read_text()
            script = script.replace("frames%120", "frames%10").replace(
                '"2 %04x %x\\n",a,p.address',
                '"%d %04x %x\\n",p.memType==emu.memType.nesChrRam and 4 or 2,a,p.address')
            script = script.replace("local frames=0", """local frames=0
emu.addEventCallback(function()
 emu.setInput({start=frames>200 and frames%241<5, a=frames>310 and frames%97<5},0)
end,emu.eventType.inputPolled)""")
            for key, file in (("@BUS@", "bus"), ("@OUT@", "rows")):
                script = script.replace(key, json.dumps((work/file).as_posix()))
            lua = work/"trace.lua"
            lua.write_text(script)
            with (output/f"mesen-{mapper}.log").open("wb") as log:
                subprocess.run([MESEN, "--testRunner", lua, rom, "--timeout=180",
                    "--doNotSaveSettings", "--nes.autoConfigureInput=false", "--nes.port1.type=NesController",
                    "--debug.scriptWindow.allowIoOsAccess=true", "--preferences.overrideSaveDataFolder=true",
                    "--preferences.saveDataFolder="+tmp], cwd=work,
                    env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"),
                    stdout=log,stderr=subprocess.STDOUT,check=True,timeout=200,
                    creationflags=subprocess.CREATE_NO_WINDOW)
            bus = (work/"bus").read_bytes()
            (output/f"cart-{mapper}.trace").write_bytes(bus)
            rows = (work/"rows").read_text().splitlines()
            assert rows[-1] == "END 1800"
            counts = Counter(row.split()[0] for row in bus.splitlines())
            assert counts[b"4"]+counts[b"2"] == 180*8
            report[mapper] = dict(name=name, header=image[:16].hex(),crc32=f"{expected:08x}",
                frames=1800, pictures=len({r.split()[-1] for r in rows if r.startswith("FRAME ")}),
                writes=counts[b"0"],chr_ram_samples=counts[b"4"],chr_rom_samples=counts[b"2"],
                trace_sha256=sha256(bus).hexdigest())
    (output/"reference.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__ == "__main__":
    main()
