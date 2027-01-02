# SPDX-License-Identifier: MIT
"""Apply the shared NSV header policy to the current board builds."""
from pathlib import Path
from shutil import copytree
from prepare_boards1311 import edit

REPO = Path(__file__).resolve().parents[1]
OUT = REPO.parent/'probes/nes-window1469'
BASE = OUT.parent/'nes-window1468'


def prepare(mode):
    link = OUT/'trial'/mode/'link'
    copytree(BASE/'trial'/mode/'link', link, dirs_exist_ok=True)
    src = link/'src'
    if mode == 'debug':
        for name, count in [('nes_runtime_board165.inc', 1), ('nes_checkpoint112.c', 2),
                            ('nes_budget210.c', 1)]:
            edit(src/name, ('1468', '1469', count))

    path = src/'nes_savefile.c'
    old = path.read_text()
    ref = (REPO/'src/nes/nes_savefile.c').read_text()
    anchor = 'static int valid('
    helper = ref[ref.index('/* Slot zero'):ref.index(anchor)]
    if 'matches_header(' not in old:
        assert old.count(anchor) == 1
        old = old.replace(anchor, helper+anchor)
        for start, end in [('    if(h.magic!=', ' goto close;'),
                           ('           n==sizeof h && h.head_crc', ';')]:
            i = old.index(start)
            j = old.index(end, i)
            assert 'h.rom_crc' in old[i:j] and 'h.head_crc' in old[i:j]
            k = ref.index('    if(!matches_header' if 'magic' in start else
                          '           n==sizeof h && matches_header')
            old = old[:i]+ref[k:ref.index(end, k)]+old[j:]
        path.write_bytes(old.encode())
    assert helper in old and old.count('matches_header(&h,id,bytes)') == 2
    for f in src.glob('nes_*.c'):
        f.touch()


if __name__ == '__main__':
    for mode in ('debug', 'release'):
        prepare(mode)
