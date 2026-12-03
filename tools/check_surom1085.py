"""Run both linked header decoders and verify the new MMC1 path on a FAT image."""
import json
from pathlib import Path
from zlib import crc32
from check_cart_state1059 import state
from check_ff3_sd1043 import Machine, fat16
from check_nes_pair1054 import drive
from check_nes_retail_return1054 import run
from package_exrom1072 import debug_crc
from prepare_surom1085 import OUT, PREVIOUS, RELEASE, PROFILE, ROM

FOLDER = Path.home() / "Downloads/test"
CASES = {
    0xd7712479: "ff1", 0xcfb3ce5b: "ff2",
    0x680b27f3: "fire14", 0x7aabbb0c: "fire010", 0x7c1cf5fe: "gaiden",
    0x12332a62: "googoo", 0xbadff59e: "sangokushi",
    0xc655f5be: "knight2", 0x810987a4: "knight3",
    0x6b370295: "danpei2", 0x9a175bce: "jump2",
}


def classify(machine, header, length):
    machine.u.mem_write(0x0807fc00, bytes(header))
    return machine.call("nes_image_id", 0x0807fc00, length)


def audit(mode, raw):
    base = PREVIOUS if mode == "debug" else RELEASE
    prior = Machine(base / mode / "link/src", fat16())
    current = Machine(OUT / mode / "link/src", drive(raw))
    current.u.mem_map(0xe000e000, 4096)
    results = {}
    profiles = set()
    for path in sorted(FOLDER.glob("*.nes")):
        data = path.read_bytes()
        header = data[:16]
        crc = crc32(data)
        old = classify(prior, header, len(data))
        new = classify(current, header, len(data))
        if old:
            profiles.add(old)
        if crc not in CASES:
            assert old == new, path.name
            continue
        assert old == 0 and new == (PROFILE if crc == 0xd7712479 else 0)
        prg = header[4] * 16384
        chr_rom = data[16 + prg:]
        assert len(data) == 16 + prg + header[5] * 8192 and not header[6] & 4
        results[CASES[crc]] = dict(crc32=f"{crc:08x}", header=header.hex(), before=old, after=new,
            mapper=(header[6] >> 4) | (header[7] & 240), prg=prg, chr_rom=len(chr_rom),
            chr_128k_crc=[f"{crc32(chr_rom[i:i+131072]):08x}" for i in range(0,len(chr_rom),131072)])
    assert set(results) == set(CASES.values())
    for pos, value in ((6, 0x10), (6, 0x16), (8, 0x10), (10, 0x77), (11, 8), (12, 1), (15, 2)):
        changed = bytearray(raw[:16])
        changed[pos] = value
        assert not classify(current, changed, len(raw))
    for size in (len(raw)-1, len(raw)+1):
        assert not classify(current, raw[:16], size)
    current.u.mem_write(0x0807fc00, b"0:/test.nes\0")
    assert current.call("nes_menu_select_rom", 0x0807fc00) == 1
    path = bytes(current.u.mem_read(current.sym["nes_board_file"],24)).split(b"\0")[0]
    assert path == b"/sd2snes/nes-su.bi3"
    return dict(headers=results, prior_profiles=sorted(profiles), image=path.decode())


if __name__ == "__main__":
    raw = (FOLDER / (ROM + ".nes")).read_bytes()
    assert crc32(raw) == 0xd7712479
    report = {mode:audit(mode, raw) for mode in ("debug", "release")}
    assert report["debug"] == report["release"]
    result = report["debug"]
    print("Both ARM links", result["prior_profiles"], result["image"], flush=True)
    result["state"] = {}
    for mode in ("debug", "release"):
        result["state"][mode] = state(PROFILE, crc32(raw), len(raw)-16, 21264, root=OUT, mode=mode)
    assert debug_crc(raw, OUT, PROFILE) == 1
    result["validated_pages"] = (len(raw)-16)//256
    result["launch"] = run(PROFILE, OUT, 1, raw=raw, image=result["image"])
    (OUT/"arm.json").write_text(json.dumps(result, indent=2)+"\n")
    print(result["launch"])
