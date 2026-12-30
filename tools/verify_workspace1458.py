# SPDX-License-Identifier: MIT
"""Recheck retained NES packages and routed inputs without repackaging."""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from images1458 import DATA, FINAL, LABELS, PROBES, audit

ROOT = Path(__file__).resolve().parents[1]


def digest(raw):
    return sha256(raw).hexdigest()


def verify():
    if not __debug__:
        raise RuntimeError('Run without -O')
    profiles = {}
    for edition in (1456, 1457, 1458):
        report = json.loads((ROOT / f'analysis/nes-cart{edition}.json').read_bytes())
        assert len(report['files']) == 2
        for name, check in report['files'].items():
            path = PROBES / f'nes-window{edition}/handoff' / name
            assert digest(path.read_bytes()) == check['sha256'], name
            with ZipFile(path) as z:
                assert z.testzip() is None
                assert len(set(z.namelist())) == len(z.namelist())
                fw = z.read('sd2snes/firmware.stm')
                assert digest(fw) == check['firmware_sha256']
                if edition == 1458:
                    mode = 'debug' if '-DEBUG-' in name else 'release'
                    assert fw == (FINAL / mode / 'link/src/obj-nes-100/firmware.stm').read_bytes()
                    for member in z.namelist():
                        if member.startswith('sd2snes/nes-') and member.endswith('.bi3'):
                            key = Path(member).stem[4:]
                            label = 'chrram-debug' if key == 'chrram' and mode == 'debug' else key
                            checksum = digest(z.read(member))
                            assert profiles.setdefault(label, checksum) == checksum
            print('PASS', name, flush=True)
    assert set(profiles) == LABELS
    for label in sorted(LABELS):
        result, raw, blob = audit(label)
        saved = json.loads((DATA / label / 'verified.json').read_bytes())
        assert all(saved[k] == value for k, value in result.items()), label
        assert saved['rbf_sha256'] == digest(raw), label
        assert profiles[label] == saved['image_sha256'] == digest(blob), label
        print('PASS', label, flush=True)


if __name__ == '__main__':
    verify()
