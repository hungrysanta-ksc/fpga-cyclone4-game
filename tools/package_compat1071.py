"""Validate the two final links and deliver the routed 256K/128K MMC3 profile."""
import csv
import json
import struct
import sys
import zipfile
import zlib
from pathlib import Path

from check_ff3_sd1043 import Machine, fat16
from check_nes_retail_return1054 import run
from package_mixed1068 import passed, read, digest, programmer, timing, decode
from prepare_compat1071 import OUT, PREVIOUS, LICKLE, TENCHI
from prepare_ff12_1066 import ROOT


def check_arm():
    games = ((LICKLE, 0x8b, "nes-m4-32.bi3", 262144), (TENCHI, 0x86, "nes-sx.bi3", 524288))
    result = {}
    for mode in ("debug", "release"):
        src = OUT / mode / "link/src"
        fw = (src / "obj-nes-100/firmware.stm").read_bytes()
        size, crc, inv = struct.unpack_from("<III", fw, 8)
        assert fw[:4] == b"STM3" and len(fw) == size + 512 <= 212992
        assert crc == zlib.crc32(fw[512:]) == (inv ^ 0xffffffff)
        for kind in ("progress", "frame", "game-last", "stop"):
            assert (f"nes-{kind}-debug1071".encode() in fw) == (mode == "debug")
        tests = result[mode] = {"flash": len(fw), "sha256": digest(fw), "games": {}}
        machine = Machine(src, fat16())
        def select(header, length, expected):
            machine.u.mem_write(0x0807fc00, bytes(header))
            actual = machine.call("nes_image_id", 0x0807fc00, length)
            assert actual == expected, (header.hex(), length, actual, expected)
        for (name, expected_crc), board, image, prg in games:
            raw = (Path.home() / "Downloads/test" / name).read_bytes()
            assert zlib.crc32(raw) == expected_crc
            header = bytearray(raw[:16])
            select(header, len(raw), board)
            select(header, len(raw) - 1, 0)
            if board == 0x8b:
                for flag in (2, 4, 8):
                    invalid = header[:]
                    invalid[6] |= flag
                    select(invalid, len(raw) + (512 if flag == 4 else 0), 0)
                header[7] = 8
                for ram in (0, 7):
                    header[10] = ram
                    select(header, len(raw), board)
                for pos, value in ((8, 16), (10, 0x70), (11, 7)):
                    invalid = header[:]
                    invalid[pos] = value
                    select(invalid, len(raw), 0)
            tests["games"][name] = {"crc32": f"{expected_crc:08x}", "board": board}
            if mode == "release":
                proof = run(board, OUT, 1, raw=raw, image="/sd2snes/" + image, expected_prg_bytes=prg)
                assert proof["menu_released"] and proof["stage_blocks"] == (len(raw)-16)//512
                tests["games"][name]["launch"] = proof
    (OUT / "arm.json").write_text(json.dumps(result, indent=2))


def package():
    check_arm()
    arm = read(OUT / "arm.json")
    fit = OUT / "fit"
    tests = {name: passed(OUT / (name+".log"), marker) for name, marker in
             (("map-rows","PASS map rows"), ("readback", "PASS readback mapping"), ("pins-1", "PASS mapper=1"), ("pins-4", "PASS mapper=4"),
              ("load", "PASS FF3 loader"), ("boot", "PASS mixed boot"))}
    result = dict(edition=1071, arm=arm, timing=timing(fit), rtl=tests,
                  reference=read(OUT / "reference.json"), archives={})
    image, result["programmer"] = programmer(fit, fit, 1071)
    assert decode(image) == (fit / "board.rbf").read_bytes()
    from check_tenchi1071 import verify
    from check_ff12_slot1066 import LEGACY, boot, install, load
    sx=OUT/"fit-sx-rows"
    title=verify()
    with (sx/"sram.tsv").open() as f:
        rows=list(csv.DictReader(f,delimiter="\t"))
    seen={(r["corner"],r["group"],r["check"]) for r in rows}
    assert len(seen)==12 and all(float(r["data_delay_ns"])>=0 for r in rows)
    legacy=(Path.home()/"Downloads"/LEGACY).read_bytes()
    for mode in arm:
        disk=fat16()
        install(boot(OUT,mode,disk),legacy)
        m=boot(OUT,mode,disk)
        assert load(m,72) and m.state==legacy[36:] and len(m.state)==45840
    sx_image,receipt=programmer(sx,sx,1071)
    assert decode(sx_image)==(sx/"board.rbf").read_bytes()
    result["tenchi"]=dict(title=title,timing=timing(sx),sram_checks=len(seen),legacy_ff12_slot_bytes=45840,programmer=receipt)
    previous = read(ROOT / "analysis/nes-compat1070.json")
    for mode, prior in previous["archives"].items():
        old = PREVIOUS / prior["zip"]
        assert digest(old.read_bytes()) == prior["sha256"]
        with zipfile.ZipFile(old) as archive:
            files = {n: archive.read("sd2snes/"+n) for n in prior["files"]}
        assert {n:digest(v) for n,v in files.items()} == prior["files"]
        assert "nes-m4-32.bi3" not in files
        files["nes-m4-32.bi3"] = image
        files["nes-sx.bi3"] = sx_image
        files["firmware.stm"] = (OUT/mode/"link/src/obj-nes-100/firmware.stm").read_bytes()
        assert digest(files["firmware.stm"]) == arm[mode]["sha256"]
        manifest = dict(edition=1071, profile=mode, files={n:digest(v) for n,v in files.items()})
        target = OUT / f"NES-1071-{mode.upper()}-SD-ROOT.zip"
        tmp = target.with_suffix(".tmp")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as archive:
            for n, v in files.items():
                archive.writestr("sd2snes/"+n, v)
            archive.writestr("manifest.json", json.dumps(manifest, indent=2))
            archive.write(ROOT/"docs/nes-compat1071.ko.md", "README-KO.txt")
        with zipfile.ZipFile(tmp) as archive:
            assert archive.testzip() is None
            assert all(digest(archive.read("sd2snes/"+n)) == h for n,h in manifest["files"].items())
        tmp.replace(target)
        result["archives"][mode] = dict(zip=target.name, sha256=digest(target.read_bytes()), **manifest)
    (ROOT / "analysis/nes-compat1071.json").write_bytes((json.dumps(result, indent=2)+"\n").encode())


if __name__ == "__main__":
    if sys.argv[1:] == ["--arm"]:
        check_arm()
    else:
        package()
