"""Exercise both linked ARM builds and assemble hardware trials after the opening agrees."""
import argparse
import json
import struct
import zipfile
import zlib
from pathlib import Path

from check_cart_state1059 import state
from check_ff3_sd1043 import Machine, fat16
from check_nes_pair1054 import drive
from check_nes_retail_return1054 import run
from check_voyage_pixels1073 import compare
from package_exrom1072 import debug_crc
from package_mixed1068 import digest, passed, programmer, timing
from probe_exrom1072 import GAMES, OUT as PREVIOUS, ROOT

OUT = PREVIOUS.parent / "nes-exrom1073"
CRC = GAMES["voyage"][1]


def board_paths(mode):
    # All installed SD filenames must survive the compact filename table.
    examples = ("Hoshi no Kirby*.nes", "Final Fantasy III*rel.DWYN*.nes", "Moai Kun*.nes",
                "Battletoads*.nes", "WaiwaiWorld 2*.nes", "Tenchi o Kurau 2*.nes",
                "Zelda no Densetsu 1*.nes", "Final Fantasy 1 & 2*.nes", "Mother*.nes",
                "Metal Max*.nes", "Tetris Flash*.nes", "Tetris 2 +*.nes", "Seirei Densetsu*.nes")
    previous = Machine(PREVIOUS/mode/"link/src", fat16())
    paths = {}
    for example in examples:
        rom, = (Path.home()/"Downloads/test").glob(example)
        raw = rom.read_bytes()
        header = 0x0807fc00
        previous.u.mem_write(header, raw[:16])
        profile = previous.call("nes_image_id", header, len(raw))
        assert profile >= 0x7c
        pointer, = struct.unpack("<I", previous.u.mem_read(previous.sym["boards"]+4*(profile-0x7c), 4))
        expected = bytes(previous.u.mem_read(pointer, 32)).split(b"\0",1)[0]
        current = Machine(OUT/mode/"link/src", drive(raw))
        current.u.mem_map(0xe000e000, 4096)
        current.u.mem_write(header,b"0:/test.nes\0")
        assert current.call("nes_menu_select_rom",header)==1
        actual = bytes(current.u.mem_read(current.sym["nes_board_file"],24)).split(b"\0",1)[0]
        assert actual==expected and current.u.mem_read(current.sym["nes_board_id"],1)[0]==profile
        paths[f"{profile:02x}"] = actual.decode()
    assert len(paths)==13
    return paths


def verify_arm(mode):
    src = OUT / mode / "link/src"
    fw = (src / "obj-nes-100/firmware.stm").read_bytes()
    size, crc, inverse = struct.unpack_from("<III", fw, 8)
    assert fw[:4] == b"STM3" and size + 512 == len(fw) <= 212992
    assert crc == (inverse ^ 0xffffffff) == zlib.crc32(fw[512:])
    for kind in ("progress", "game-last", "frame", "stop"):
        assert (f"nes-{kind}-debug1073".encode() in fw) == (mode == "debug")
    rom = (Path.home() / "Downloads/test" / GAMES["voyage"][0]).read_bytes()
    assert zlib.crc32(rom) == CRC
    machine = Machine(src, fat16())
    for geometry, expected in ((rom, 0x8c), (rom[:-1], 0)):
        machine.u.mem_write(0x0807fc00, geometry[:16])
        assert machine.call("nes_image_id", 0x0807fc00, len(geometry)) == expected
    assert state(0x8c, CRC, len(rom)-16, 22280, root=OUT, mode=mode) == 22280
    bad = rom[:-1] + bytes([rom[-1] ^ 1])
    result = dict(previous_board_paths=board_paths(mode), flash=len(fw), sha256=digest(fw), battery=8192, state=22280)
    if mode == "debug":
        assert debug_crc(rom, OUT, 0x8c) == 1 and debug_crc(bad, OUT, 0x8c) == 0
        result["crc_blocks"] = 5120
    else:
        for key, data in (("launch", rom), ("changed", bad)):
            result[key] = run(0x8c, OUT, 1, raw=data, image="/sd2snes/nes-ex5.bi3", reject_crc=key=="changed")
    (OUT/f"arm-{mode}.json").write_text(json.dumps(result, indent=2))


def package():
    opening=compare()
    routed = OUT/"fit-init"
    fit = timing(routed)
    # The explicit power-on contents resolve a simulation X. Quartus emitted
    # exactly the same hardware for the opening/restore run and the bus run.
    prior_fit = OUT/"fit-prg/board.rbf"
    same_preinit = None
    if prior_fit.is_file():
        same_preinit = prior_fit.read_bytes() == (routed/"board.rbf").read_bytes()
        assert same_preinit
    base = json.loads((ROOT/"analysis/nes-exrom1072.json").read_bytes())
    logs = {name: passed(OUT/f"{name}.log", "PASS") for name in ("pins", "load", "readback", "boot", "physical")}
    logs["resume"] = passed(OUT/"resume-5-vsim.log","PASS cartridge CPU resume")
    image, receipt = programmer(routed, OUT, 1073)
    source=OUT/"board"
    modules=("board.qsf","cart_nrom.sv","nes_probe.sv","nes_exrom_voyage1073.sv","rtl/nes.v","rtl/savestates.vhd",
             "nes_rom_loader.sv","nes_rom_boot.sv","nes_checkpoint_memory.sv","nes_rom_service.sv","nes_rom_physical.sv")
    result = dict(edition=1073, board_sources={n:digest((source/n).read_bytes()) for n in modules}, fit=fit, identical_preinit_rbf=same_preinit, programmer=receipt, opening=opening, tests=logs, archives={}, arm={})
    for mode, prior in base["archives"].items():
        verified = json.loads((OUT/f"arm-{mode}.json").read_bytes())
        archive = PREVIOUS/prior["zip"]
        assert digest(archive.read_bytes()) == prior["sha256"]
        with zipfile.ZipFile(archive) as z:
            files = {n:z.read("sd2snes/"+n) for n in prior["files"]}
        assert {n:digest(data) for n,data in files.items()} == prior["files"]
        files["nes-ex5.bi3"] = image
        files["firmware.stm"] = (OUT/mode/"link/src/obj-nes-100/firmware.stm").read_bytes()
        assert digest(files["firmware.stm"]) == verified["sha256"]
        result["arm"][mode] = verified
        manifest = dict(edition=1073, profile=mode, files={n:digest(v) for n,v in files.items()})
        target = OUT/f"NES-1073-{mode.upper()}-SD-ROOT.zip"
        tmp = target.with_suffix(".tmp")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for name, contents in files.items():
                z.writestr("sd2snes/"+name, contents)
            z.writestr("manifest.json", json.dumps(manifest, indent=2))
            z.write(ROOT/"docs/nes-voyage1073.ko.md", "README-KO.txt")
        with zipfile.ZipFile(tmp) as z:
            assert z.testzip() is None and all(digest(z.read("sd2snes/"+n))==h for n,h in manifest["files"].items())
        tmp.replace(target)
        result["archives"][mode] = dict(zip=target.name, sha256=digest(target.read_bytes()), **manifest)
    (ROOT/"analysis/nes-voyage1073.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("debug","release","package"))
    requested = parser.parse_args().action
    package() if requested=="package" else verify_arm(requested)
