# SPDX-License-Identifier: MIT
"""Read the local NES library without changing user files or importing them into Git."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
from zlib import crc32

ROOT = Path.home() / 'Documents' / 'ROMS'


def paths(ext):
    root = ROOT.resolve(strict=True)
    for path in sorted(root.rglob('*' + ext)):
        if path.is_file() and path.resolve().is_relative_to(root):
            yield path


@lru_cache
def index():
    games = {}
    for path in paths('.nes'):
        raw = path.read_bytes()
        key = crc32(raw)
        row = (sha256(raw).digest(), len(raw) - 16)
        if key in games and games[key][0] != row:
            raise ValueError(f'ambiguous ROM CRC {key:08x}')
        games.setdefault(key, (row, []))[1].append(path)
    return games


def rom(crc, title=None):
    choices = index()[crc][1]
    return next((p for p in choices if p.name == title), choices[0])


def header(path):
    data = path.read_bytes()
    magic, version, key, size, slot, n, gen, payload, check = unpack_from('<4s8I', data)
    if (magic != b'NESS' or version != 1 or slot > 4 or n != len(data) - 36 or
            check != crc32(data[:32]) or payload != crc32(data[36:])):
        raise ValueError(f'invalid NSV header or payload in {path.name}')
    return key, size, slot, gen


def save(crc, slot, generation):
    # Historic captures pin a particular generation, even if newer files exist.
    wanted = (crc, index()[crc][0][1], slot, generation)
    matches = [p for p in paths('.nsv') if header(p) == wanted]
    if not matches or len({sha256(p.read_bytes()).digest() for p in matches}) != 1:
        raise ValueError(f'need one distinct state for {crc:08x}, slot {slot}, generation {generation}')
    return matches[0]


if __name__ == '__main__':
    games = index()
    slots = [header(f) for f in paths('.nsv')]
    print(sum(len(x[1]) for x in games.values()), 'ROM files,', len(games), 'distinct,', len(slots), 'valid NSV files')
    missing = {k for k, n, _, _ in slots if k not in games or games[k][0][1] != n}
    for k in sorted(missing):
        print('No matching ROM for', f'{k:08x}')
