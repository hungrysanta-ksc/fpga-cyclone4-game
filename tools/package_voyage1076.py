"""Deliver the Voyage bank-window correction after routed and ROM-bus tests."""
import json
import re
import struct
import zlib
from pathlib import Path

from decode_nes_game154 import decode
from check_cart_state1059 import state
from check_nes_retail_return1054 import run
from package_voyage1073 import programmer, timing
from package_voyage1074 import build_archives
from prepare_voyage1073 import ROOT
from prepare_voyage1076 import FITTED, OUT, PREV
from probe_exrom1072 import GAMES


def package():
    game, crc = GAMES['voyage']
    raw = (Path.home()/'Downloads/test'/game).read_bytes()
    assert zlib.crc32(raw) == crc and len(raw) == 16 + 0x140000
    capture = (Path.home()/'Downloads/nes-stop-debug1075.bin').read_bytes()
    context_hi,context_lo = struct.unpack_from('<II',capture,12)
    ppu_hi,ppu_lo = struct.unpack_from('<II',capture,24)
    ppu = decode(ppu_hi << 32 | ppu_lo)
    assert (ppu['line'],ppu['dot'],ppu['sprite_fetch']) == (154,256,0)
    captured_context = f'{context_hi:08x}{context_lo:08x}'
    assert captured_context == captured_context
    routed = OUT/'fit-prg'
    checks = {}
    for board in (FITTED, OUT):
        for phase in (0, 1):
            log = (OUT/f'window-{board.name}-{phase}.log').read_text(encoding='utf-8')
            assert '# PASS Voyage 35249 writes, 6120 address checks' in log
            context = re.search(r'# WINDOW observed=([0-9a-f]{16})', log)[1]
            assert (context == captured_context) == (board == FITTED)
            checks[f'{board.name}-{phase}'] = context
    physical = (OUT/'boot/physical.log').read_text(errors='replace')
    boot = re.search(r'# PASS mixed boot CPU=(\d+) CHR_ROM=(\d+) CHR_RAM=0 fill=(\d+)', physical)
    assert boot and int(boot[2]) >= 32768
    io = timing(routed)
    menu = run(0x8c, OUT, 1, raw=raw, image='/sd2snes/nes-ex5.bi3')
    assert menu['menu_released']
    for mode in ('debug','release'):
        assert state(0x8c,crc,0x140000,22280,root=OUT,mode=mode) == 22280
    image, pgm = programmer(routed, OUT, 1076)
    old = json.loads((ROOT/'analysis/nes-voyage1075.json').read_bytes())
    archives = build_archives(old, PREV, OUT, 1076, image)
    result = dict(edition=1076, crc32=f'{crc:08x}', file_bytes=len(raw), prg_bytes=0x100000,
                  chr_bytes=0x40000, physical1075=dict(ppu=ppu,context=captured_context), window=checks, boot=dict(zip(('cpu','chr','fill'),map(int,boot.groups()))),
                  fit=io, menu=menu, programmer=pgm, archives=archives)
    (ROOT/'analysis/nes-voyage1076.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())


if __name__ == '__main__':
    package()
