# SPDX-License-Identifier: MIT
"""Check observed 268.0 banking against a DB-disabled Mesen trace."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile
from zlib import crc32
import probe_surom1085 as reference
from cool_cart1413 import OUT


def legacy_controls(root, out):
    """Test all original MXR modes and both battery-backed 256 KiB MMC1 games."""
    from unittest.mock import patch
    import check_fps1408 as linked
    from check_cart_state1059 import state
    import play_boards1348 as mxr
    import play_boards1334 as ms
    root, out = Path(root), Path(out)
    out.mkdir(parents=True)
    results = dict(links={}, games={})
    for mode in ('debug', 'release'):
        obj = Path(mode)/'link/src/obj-nes-100'
        (out/obj).mkdir(parents=True)
        for file in ('firmware.stm', 'sd2snes.elf'):
            shutil.copyfile(root/obj/file, out/obj/file)
        results['links'][mode] = sha256((out/obj/'firmware.stm').read_bytes()).hexdigest()
    for family, image, words, keys in (
            (mxr, 'mxr', 2146, ('poiz', 'kuro', 'moon', 'metal')),
            (ms, 'ms', 2658, ('zelda', 'link'))):
        for key in keys:
            name, crc = family.GAMES[key]
            chip = family.CARTS[name][0]
            src = family.rom(key)
            raw = src.read_bytes()
            assert crc32(raw) == crc
            tag = 'old-' + key
            with patch.object(linked, 'GAMES', {tag:(chip, image, words)}), \
                 patch.object(linked, 'rom', lambda _: src):
                linked.check(out, tag, trace=True)
            item = json.loads((out/(tag+'-check.json')).read_text())
            item.update(board=chip, image=image, battery=bool(raw[6] & 2))
            item['state_bytes'] = state(chip, crc, len(raw)-16, words*8, root=out,
                                        has_battery=item['battery'], check_lengths=True)
            results['games'][key] = item
    (out/'legacy.json').write_text(json.dumps(results, indent=2)+'\n')
    return results


def palette(out, questa, board=OUT/'cool02/cool'):
    """Reuse the 1242 equivalence test on the retail rasterizer ports."""
    from test_nes_sram1211 import TB, run_process
    from cool_cart1413 import RAM
    out = Path(out)
    out.mkdir(parents=True)
    name = 'nes_native_raster181.sv'
    (out/'ref.sv').write_text((RAM/name).read_text().replace(
        'module nes_native_raster181', 'module reference1242'))
    tb = (TB/'palette1242_tb.sv').read_text()
    assert tb.count('.fine1241(),.column1187(),') == 2
    (out/'palette1242_tb.sv').write_text(tb.replace('.fine1241(),.column1187(),', ''))
    # Questa opens its compiled library via SQLite, which fails on this
    # host when the working directory contains Korean characters.
    with tempfile.TemporaryDirectory(prefix='palette268-') as folder:
        wd = Path(folder)
        shutil.copyfile(board/name, wd/name)
        for src in ('ref.sv', 'palette1242_tb.sv'):
            shutil.copyfile(out/src, wd/src)
        def execute(tool, args):
            return run_process(Path(questa)/(tool+'.exe'), args, wd, out/(tool+'.log'), 300)
        execute('vlib', ['work'])
        execute('vlog', ['-sv', name, 'ref.sv', 'palette1242_tb.sv'])
        log = execute('vsim', ['-c', 'palette1242_tb', '-do', 'run -all; quit -f'])
    assert 'PASS1242 palette=39 rows=8736 early=1' in log and '** Fatal:' not in log


def boot268(work=OUT/'cool02'):
    """Verify debug load, SD staging and PSRAM readback on a PRG-only image."""
    from loader_cart1102 import TESTS, run
    tb = (TESTS/'namco1099_loader.sv').read_text()
    for before, after in (
            ("8'h92", "8'hbf"), (".short_prg(short_prg),", ""),
            ('half<=1', 'half<=0'),
            ("prg=half?'h20000:'h40000;n=prg*2;", "prg='h100000;n=prg;"),
            ("edge_write(prg-1);edge_write(prg);edge_write(prg+8);",
             "edge_write('h7ffff);edge_write('h80000);"),
            ('addr=prg;addr<=n;addr+=prg', "addr='h80000;addr<=n;addr+='h80000"),
            ("16'ha6a6", "16'ha65b"),
            ("rx[3]!==8'ha6", "rx[3]!==expected"),
            ("packet('h68,address,8'ha6);", "packet('h68,address,expected);"),
            ("task automatic readback(input int address);",
             """task automatic readback(input int address);
  byte expected;
  expected=address[0]?8'h5b:8'ha6;"""),
            # 1 MiB has 20 physical address bits. The 21st bit is the end
            # sentinel, already covered by the rejected request at n.
            ("force check_response_address=21'h100000", "force check_response_address=21'h080000"),
            ("!inject && boot.check_pins!==pins(check_address)",
             "!inject && (boot.check_pins!==pins(check_address) || check_response_address!==check_address || check_response_address[20]!==1'b0)"),
            ("PASS N163", "PASS COOL268")):
        assert before in tb, before
        tb = tb.replace(before, after)
    return run('loader-cool268', work/'cool', 'namco1099_loader', tb,
               'nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi', OUT=work)


def capture():
    source = next(p for p in (Path.home()/'Downloads/nes8').glob('*.nes')
                  if crc32(p.read_bytes()) == 0xe0b5fb0c)
    folder = OUT/'coolref'
    scripts = folder/'tests/nes-functional'
    scripts.mkdir(parents=True, exist_ok=True)
    template = Path(__file__).resolve().parents[1]/'tests/nes-functional/banks1085.lua'
    text = template.read_text().replace('if a>=0x8000 or a<0x5c00 then','if a>=0x6000 then')
    text = text.replace('v,emu.getState().masterClock','v,frame').replace('3600','1800')
    (scripts/'cool.lua').write_text(text)
    previous = reference.ROOT
    try:
        reference.ROOT = folder
        return reference.run_script('cool', source, 'cool', folder, disable_db=True)
    finally:
        reference.ROOT = previous


def verify(data):
    pages = {1:set(), 3:set()}
    samples = Counter()
    outer = bytearray(4)
    regs = bytearray([0, 2, 4, 5, 6, 7, 0, 1])
    select = 0
    locked_writes = 0
    raw = data.decode().splitlines()
    assert raw[-1] == 'END 1800'
    for line in raw[:-1]:
        kind, addr, value, frame = [int(s, 16) for s in line.split()]
        if not kind:
            if addr < 0x8000:
                if (outer[3] & 0x90) == 0x80:
                    locked_writes += 1
                else:
                    outer[addr & 3] = value
            elif addr & 0xe001 == 0x8000:
                select = value
            elif addr & 0xe001 == 0x8001:
                regs[select & 7] = value
        elif kind in pages:
            # Validate just the modes observed in this capture.
            assert outer[0] == outer[2] == 0 and outer[1] in (0, 0x40) and outer[3] in (0, 0x80)
            if kind == 1:
                slot = addr >> 13 & 3
                if select & 0x40 and not slot & 1:
                    slot ^= 2
                bank = (regs[6], regs[7], 254, 255)[slot] & (127 if outer[1] else 63)
                expected = bank << 13
            else:
                slot = (addr >> 10) ^ (4 if select & 128 else 0)
                bank = ((regs[slot//2] & 254) | (slot & 1)) if slot < 4 else regs[slot-2]
                expected = (bank & 63) << 10
            assert value == expected, (frame, addr, value, expected)
            samples[kind] += 1
            pages[kind].add(bank)
    assert samples == {1:7200, 3:14400} and locked_writes > 0
    assert max(pages[1]) == 127 and 8 <= max(pages[3]) < 64
    return dict(frames=1800, prg_checks=samples[1], chr_checks=samples[3],
                highest_prg_page=max(pages[1]), highest_chr_page=max(pages[3]),
                writes_after_lock=locked_writes)


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == 'legacy':
        legacy_controls(OUT/sys.argv[2], OUT/sys.argv[3])
    else:
        print(json.dumps(verify(capture())))
