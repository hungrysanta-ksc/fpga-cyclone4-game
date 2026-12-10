"""Package the two routed mixed-CHR boards with their matched cartridge loader."""
import json
import re
import struct
import zipfile
import zlib
from pathlib import Path

from check_ff12_slot1066 import LEGACY, boot, fat16, install, load
from nes_cf68_pair_preflight import decode
from package_ff12_1066 import digest
from package_nes_kirby1027 import programmer, timing
from prepare_ff12_1066 import OUT as PREVIOUS, ROOT
from prepare_mixed_owner1068 import OUT


def read(path):
    return json.loads(path.read_bytes())


def passed(path, marker):
    log = path.read_text(errors="replace")
    assert marker in log and "# Errors: 0," in log, path
    return next(line.strip("# ") for line in log.splitlines() if marker in line)


def package():
    previous = read(ROOT / "analysis/nes-ff12-1066.json")["archives"]
    result = {"edition": 1068, "physical": False, "boards": {}, "archives": {}}
    images = {}
    for mapper, nbytes in ((191, 655360), (192, 786432)):
        routed = OUT / f"fit-fields-{mapper}"
        tests = {}
        for name, marker in (("irq", "PASS mixed MMC3 A12"),
                             ("mixed_tile1067_tb", "PASS mixed tile"),
                             ("mixed_snapshot1067_tb", "PASS M9K snapshot"),
                             ("lanes", "PASS lane requests=1536 plans=128"),
                             ("loader", f"PASS FF3 loader {nbytes} accepted bytes")):
            tests[name] = passed(OUT / f"lanes-{name}-{mapper}.log", marker)
        tests["boot"] = passed(OUT / f"resume-{mapper}-vsim.log", "PASS mixed boot")
        counts = re.fullmatch(r"PASS mixed boot CPU=(\d+) CHR_ROM=(\d+) CHR_RAM=(\d+) fill=(\d+) IRQ=(\d+)", tests["boot"])
        assert counts
        cpu, chr_rom, chr_ram, fill, _ = map(int, counts.groups())
        assert cpu >= 1000 and chr_rom >= 4096 and fill >= 1000
        if mapper == 192:
            assert chr_ram > 0
        image, receipt = programmer(routed, routed, 1068)
        assert decode(image) == (routed / "board.rbf").read_bytes()
        images[f"nes-{mapper}.bi3"] = image
        result["boards"][mapper] = dict(timing=timing(routed), tests=tests, programmer=receipt)
    for mode, prior in previous.items():
        old = PREVIOUS / prior["zip"]
        assert digest(old.read_bytes()) == prior["sha256"]
        with zipfile.ZipFile(old) as archive:
            files = {n: archive.read("sd2snes/" + n) for n in prior["files"]}
        assert {n: digest(v) for n, v in files.items()} == prior["files"]
        fw = (OUT / mode / "link/src/obj-nes-100/firmware.stm").read_bytes()
        size, crc, inv = struct.unpack_from("<III", fw, 8)
        assert fw[:4] == b"STM3" and len(fw) == size+512 <= 212992 and zlib.crc32(fw[512:]) == crc == (inv ^ 0xffffffff)
        for kind in ("progress", "game-last", "frame", "stop"):
            assert (f"nes-{kind}-debug1068".encode() in fw) == (mode == "debug")
        runs = {}
        for mapper, size, pages in ((191, 15120, 1280), (192, 17168, 1536)):
            run = read(OUT / f"{mode}-{mapper}.json")
            assert run["restored_bytes"] == size and run["battery_bytes"] == 8192 and run["flash_bytes"] == len(fw)
            if mode == "release":
                assert run["launch"]["menu_released"] and run["launch"]["stage_blocks"] == pages
            runs[mapper] = run
        legacy = (Path.home() / "Downloads" / LEGACY).read_bytes()
        disk = fat16()
        install(boot(OUT, mode, disk), legacy)
        machine = boot(OUT, mode, disk)
        assert load(machine, 72) and machine.state == legacy[36:] and len(machine.state) == 45840
        files.update(images)
        files["firmware.stm"] = fw
        manifest = dict(edition=1068, profile=mode, files={n:digest(v) for n,v in files.items()})
        target = OUT / f"NES-1068-{mode.upper()}-SD-ROOT.zip"
        tmp = target.with_suffix(".tmp")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as archive:
            for n, v in files.items():
                archive.writestr("sd2snes/" + n, v)
            archive.writestr("manifest.json", json.dumps(manifest, indent=2))
            archive.write(ROOT / "docs/nes-mixed1068.ko.md", "README-KO.txt")
        with zipfile.ZipFile(tmp) as archive:
            assert archive.testzip() is None
            assert {n:digest(archive.read("sd2snes/"+n)) for n in files} == manifest["files"]
        tmp.replace(target)
        result["archives"][mode] = dict(zip=target.name, sha256=digest(target.read_bytes()), arm=runs, ff12_slot1_bytes=len(machine.state), **manifest)
    (ROOT / "analysis/nes-mixed1068.json").write_bytes((json.dumps(result, indent=2)+"\n").encode())


if __name__ == "__main__":
    package()
