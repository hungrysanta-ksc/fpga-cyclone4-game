# SPDX-License-Identifier: MIT
"""Check every 1447 LEFT1435 route against the shipped BI3 and its receiver source."""
import json
import re
from hashlib import sha256
from zipfile import ZipFile
from prepare_boards1311 import PROBES, REPO

OLD = PROBES / 'nes-window1447'
NEW = PROBES / 'nes-window1448'


def read(path):
    return json.loads(path.read_bytes())


def receiver(folder):
    program = bytes.fromhex((folder / 'sink-program.hex').read_text())
    assert len(program) == 7168, folder
    return sha256(program).hexdigest()


def selected(root, mode):
    header = root / 'trial' / mode / 'link/src/nes_resident211.h'
    clause, = [s for s in header.read_text().splitlines() if s.startswith('#define LEFT1435 ')]
    terms = clause.removeprefix('#define LEFT1435 ').strip('()').split(' || ')
    assert all(re.fullmatch(r'nes_board_id==0x[0-9a-f]{2}', term) for term in terms)
    return sorted(term[-2:] for term in terms)


def audit():
    modes = ('debug', 'release')
    ids = selected(OLD, 'debug')
    assert len(ids) == len(set(ids)) == 14
    routes = read(REPO / 'analysis/nes-fps1433.json')['inventory']['active']
    routes['c6'] = 'nes-jbr.bi3'
    owners = {}
    for key in ids:
        owners.setdefault(routes[key], []).append(key)
    # 1436 updated the receiver in-place on five of today's nine left-column images.
    sources = {name: ('1436/' + name, 'client') for name in ('mdu', 'sxu', 'sh2u', 'x5u', 'm5a')}
    sources.update(m5u=('1435/direct03', 'fit/inputs'), fk=('1438/fk', 'fit/inputs'),
                   n19r=('1442/n19r', 'fit128/inputs'), jbr=('1446', 'jbr/fit/inputs'))
    assert set(owners) == {f'nes-{name}.bi3' for name in sources}
    target = read(PROBES / 'nes-window1435/column/test04/result.json')['program_sha256']
    stale = []
    for mode in modes:
        assert selected(OLD, mode) == ids
        if (NEW / 'trial' / mode / 'link/src/nes_resident211.h').exists():
            assert selected(NEW, mode) == ids
        with ZipFile(OLD / 'handoff' / f'NES-1447-{mode.upper()}-SD-ROOT.zip') as z:
            manifest = json.loads(z.read('manifest.json'))['files']
            for name, (source, client) in sources.items():
                root = PROBES / ('nes-window' + source)
                filename = f'nes-{name}.bi3'
                blob = z.read('sd2snes/' + filename)
                assert blob == (root / filename).read_bytes(), filename
                assert sha256(blob).hexdigest() == manifest[filename]
                digest = receiver(root / client)
                if client == 'client':
                    report = read(root / 'checked.json')
                    assert report['receiver'] == digest and report['image'] == manifest[filename]
                if digest != target:
                    stale.append((mode, name))
    assert stale == [(mode, 'jbr') for mode in modes], stale
    assert receiver(NEW / 'jbr/jbr') == target
    return dict(profiles=len(ids), boards=len(sources), assignments=owners,
                prior_modes=list(modes), stale_1447=['nes-jbr.bi3'],
                jbr_prior=receiver(PROBES / 'nes-window1446/jbr/fit/inputs'),
                checked_receiver=target, stale_after_jbr_replacement=[])


if __name__ == '__main__':
    print(json.dumps(audit(), indent=2))
