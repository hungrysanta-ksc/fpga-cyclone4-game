"""Build the renamed ARM editions and package the tested retained-ROM VRC6 loader."""
import json
import shutil
import sys
import zipfile

from package_mixed1068 import digest, passed, programmer, timing
from package_vrc61078 import arm as verify_arm
from prepare_nes_kirby1023 import edit
from quickload_fix1080 import OUT, PRIOR
from probe_vrc61078 import ROOT


def prepare(mode):
    src = OUT / mode / 'link' / 'src'
    shutil.copytree(PRIOR / mode / 'link', src.parent, dirs_exist_ok=True)
    if mode == 'debug':
        for name in ('nes_checkpoint112.c', 'nes_menu_diagnostic.c'):
            edit(src, name, ('debug1079', 'debug1080'))
        edit(src, 'nes_checkpoint112.c', ('DEBUG1079', 'DEBUG1080'))
        edit(src, 'nes_budget210.c', ('edition=1079', 'edition=1080'))
        (src / 'nes_h1_stm32.c').touch()


def package():
    previous = json.loads((ROOT / 'analysis/nes-vrc61079.json').read_bytes())
    route = OUT / 'fit'
    fit = timing(route)
    tests = {
        name: passed(OUT / 'loader-test' / (name + '.log'), marker)
        for name, marker in (
            ('vrc6_1079-vrc6_control', 'PASS 1079 debug FINISH -> START -> slot STOP rejected with error 3'),
            ('vrc6_1080-normal', 'PASS cold validation, slot restart, ordinary STOP'),
            ('vrc6_1080-vrc6_full_length', 'PASS VRC6 393216-byte release image, count, two slot STOP/STARTs, ordinary STOP'),
        )
    }
    slot = json.loads((OUT / 'slot-replay/verify-nes-vrc61080.json').read_bytes())
    assert slot['rtl']['fields'] == 3
    for mode in ('debug', 'release'):
        assert slot['arm'][mode] == dict(selected='1a', serial=3, payload_bytes=21264)
        assert slot['rtl']['pixels'][mode]['reconstructed_mismatches'] == 0
    image, receipt = programmer(route, OUT, 1080)
    report = dict(edition=1080, fit=fit, loader_tests=tests, slot_replay=slot, programmer=receipt, archives={})
    for mode, prior in previous['archives'].items():
        archive = PRIOR / prior['zip']
        assert digest(archive.read_bytes()) == prior['sha256']
        with zipfile.ZipFile(archive) as z:
            files = {n: z.read('sd2snes/' + n) for n in prior['files']}
        assert {n: digest(v) for n, v in files.items()} == prior['files']
        fw = (OUT / mode / 'link/src/obj-nes-100/firmware.stm').read_bytes()
        arm = json.loads((OUT / f'arm-{mode}.json').read_bytes())
        assert arm['sha256'] == digest(fw)
        files.update({'nes-vrc6.bi3': image, 'firmware.stm': fw})
        manifest = dict(edition=1080, profile=mode, files={n: digest(v) for n, v in files.items()})
        target = OUT / f'NES-1080-{mode.upper()}-SD-ROOT.zip'
        tmp = target.with_suffix('.tmp')
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
            for n, v in files.items():
                z.writestr('sd2snes/' + n, v)
            z.writestr('manifest.json', json.dumps(manifest, indent=2))
            z.write(ROOT / 'docs/nes-vrc6-quickload1080.ko.md', 'README-KO.txt')
        with zipfile.ZipFile(tmp) as z:
            assert z.testzip() is None
            assert all(digest(z.read('sd2snes/' + n)) == h for n, h in manifest['files'].items())
        tmp.replace(target)
        report['archives'][mode] = dict(zip=target.name, sha256=digest(target.read_bytes()), arm=arm, **manifest)
    (ROOT / 'analysis/nes-vrc61080.json').write_bytes((json.dumps(report, indent=2) + '\n').encode())


if __name__ == '__main__':
    if sys.argv[1] == 'prepare':
        for mode in ('debug', 'release'):
            prepare(mode)
    elif sys.argv[1] == 'verify':
        verify_arm(sys.argv[2], OUT, 1080)
    elif sys.argv[1] == 'package':
        package()
    else:
        raise SystemExit('expected prepare, verify MODE, or package')
