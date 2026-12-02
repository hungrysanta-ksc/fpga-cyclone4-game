"""Verify and package the mapper 165 and VRC4 images with their tested ARM links."""
import json
import zipfile

from package_mixed1068 import digest, passed, programmer, timing
from prepare_sh21081 import OUT
from probe_vrc61078 import ROOT


def read(path):
    return json.loads(path.read_bytes())


def package():
    prior_dir = OUT.parent / 'nes-vrc61080'
    prior = read(ROOT / 'analysis/nes-vrc61080.json')['archives']
    pixels = read(OUT / 'boot-pixels.json')
    pixel_inputs = read(OUT / 'boot-pixels-inputs.json')
    assert pixel_inputs['cart_nrom_sha256'] == digest((OUT / 'board/cart_nrom.sv').read_bytes())
    assert pixel_inputs['boot_log_sha256'] == digest((OUT / 'boot-vsim.log').read_bytes())
    for mode in ('debug', 'release'):
        assert len(pixels[mode]) == 2
        assert all(frame['reconstructed_mismatches'] == 0 for frame in pixels[mode].values())
    mesen = {}
    for run, directory in [('demo', OUT), ('chapter_1', OUT / 'start-route')]:
        rows = (directory / 'mesen-fields.tsv').read_text().splitlines()
        fields, rom_reads, ram_reads, pages, writes, irq_enables = map(int, rows[-1].split()[1:])
        assert rows[-1].startswith('END ') and fields == 3600 and min(rom_reads, ram_reads, pages, writes) > 0
        mesen[run] = dict(fields=fields, sampled_CHR_ROM=rom_reads, sampled_CHR_RAM=ram_reads,
                          CHR_ROM_pages=pages, mapper_writes=writes, IRQ_enables=irq_enables)
    routes = read(OUT / 'physical-routes.json')
    assert routes['passed'] and routes['source_vectors'] == 1048576 and routes['shared_synthesis_source_files'] == 9
    assert routes['rbf_sha256'] == digest((OUT / 'fit-mux/board.rbf').read_bytes())
    vrc4 = read(OUT / 'vrc4-arm.json')
    assert vrc4['debug'] == vrc4['release'] == 21264
    assert vrc4['launch']['stage_blocks'] == 768 and vrc4['launch']['menu_released']
    ff3 = read(OUT / 'ff3-nes2-arm.json')
    assert ff3['state_bytes'] == {'debug': 21264, 'release': 21264}
    assert ff3['debug_crc_pages'] == 2048 and ff3['rejected_other_container_crc']
    assert ff3['launch']['stage_blocks'] == 1024 and ff3['launch']['menu_released']
    checks = {
        'pins': ('pins-test.log', 'PASS mapper165 pins'),
        'outstanding_rom': ('pending-test.log', 'PASS mapper165 outstanding'),
        'chapter_pins': ('chapter-pins.log', 'PASS Chapter 1 CHR pins'),
        'boot_slot': ('boot-vsim.log', 'PASS Fire Emblem'),
        'cold_restart': ('loader-normal.log', 'PASS cold validation'),
        'retained': ('loader-fire_full_length.log', 'PASS mapper165 655360-byte'),
        'vrc4_control': ('test-21/vrc4_1059-vrc4_control.log', 'PASS shipped VRC4'),
        'vrc4_restart': ('test-21/vrc4_1081-vrc4_full_length.log', 'PASS VRC4 393216-byte'),
        'vrc4_stop': ('test-21/vrc4_1081-normal.log', 'PASS cold validation'),
        'vrc4_count': ('vrc4_stop_count1081-m21-count.log', 'PASS VRC4 integrated byte count'),
        'vrc4_length': ('ff3_load_count_tb-m21-count.log', 'PASS FF3 loader 393216'),
    }
    result = dict(edition=1081, physical=False, boards={}, boot_pixels=pixels, pixel_inputs=pixel_inputs, mesen=mesen, paths=routes,
                  vrc4_arm=vrc4, ff3_nes2=ff3,
                  tests={key: passed(OUT / log, marker) for key, (log, marker) in checks.items()},
                  archives={})
    images = {}
    for name, route in [('nes-m165.bi3', 'fit-mux'), ('nes-m21.bi3', 'fit-21-final2')]:
        path = OUT / route
        board = timing(path)
        images[name], board['programmer'] = programmer(path, path, 1081)
        result['boards'][name] = board
    for mode, previous in prior.items():
        old_zip = prior_dir / previous['zip']
        assert digest(old_zip.read_bytes()) == previous['sha256']
        with zipfile.ZipFile(old_zip) as archive:
            files = {n: archive.read('sd2snes/' + n) for n in previous['files']}
        assert {n: digest(v) for n, v in files.items()} == previous['files']
        assert 'nes-m165.bi3' not in files and 'nes-m21.bi3' in files
        fw = (OUT / mode / 'link/src/obj-nes-100/firmware.stm').read_bytes()
        arm = read(OUT / f'arm-{mode}.json')
        assert digest(fw) == arm['sha256'] and len(fw) == arm['flash'] <= 212992
        assert arm['sha256'] == pixel_inputs['firmware_sha256'][mode]
        assert arm['prior_profile'] == 0 and arm['profile'] == 0x8e
        assert arm['battery_bytes'] == 8192 and arm['state_bytes'] == 17168
        if mode == 'release':
            assert arm['launch']['stage_blocks'] == 1280 and arm['launch']['menu_released']
        files.update(images)
        files['firmware.stm'] = fw
        manifest = dict(edition=1081, profile=mode, files={n: digest(v) for n, v in files.items()})
        target = OUT / f'NES-1081-{mode.upper()}-SD-ROOT.zip'
        tmp = target.with_suffix('.tmp')
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr('sd2snes/' + name, data)
            archive.writestr('manifest.json', json.dumps(manifest, indent=2))
            archive.write(ROOT / 'docs/nes-fire1081.ko.md', 'README-KO.txt')
        with zipfile.ZipFile(tmp) as archive:
            assert archive.testzip() is None
            assert set(archive.namelist()) == {'sd2snes/' + n for n in files} | {'manifest.json', 'README-KO.txt'}
            assert all(digest(archive.read('sd2snes/' + n)) == h for n, h in manifest['files'].items())
        tmp.replace(target)
        result['archives'][mode] = dict(zip=target.name, sha256=digest(target.read_bytes()), arm=arm, **manifest)
    (ROOT / 'analysis/nes-fire1081.json').write_bytes((json.dumps(result, indent=2) + '\n').encode())


if __name__ == '__main__':
    package()
