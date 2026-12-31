# SPDX-License-Identifier: MIT
"""Restore the supplied VRC4d slot without input and collect NMI references."""
from pathlib import Path
from unittest.mock import patch
from nes_library1458 import save, rom, header
import play_boards1350 as ref

REPO = Path(__file__).resolve().parents[1]
OUT = REPO.parent/'probes/nes-window1470'
BASE = OUT.parent/'nes-window1469'
CRC = 0x1f590c8c


def slot():
    path = save(CRC, 1, 1)
    assert header(path) == (CRC, 0x80000, 1, 1)
    return path.read_bytes()[36:]


if __name__ == '__main__':
    with patch.multiple(ref, slot=slot, rom=lambda _:rom(CRC)):
        ref.capture(OUT/'idle', 'false', 1402)
