"""Use the checkpoint controller's paused acknowledgement for mapper state I/O."""
import sys
from shutil import copytree

from prepare_voyage1073 import replace
from prepare_voyage1076 import OUT as BASE

OUT = BASE.parent/'nes-exrom1077'

def prepare(target):
    if target == 'board':
        dst = OUT/'board'
        copytree(BASE/'board', dst, dirs_exist_ok=True)
        nes = dst/'rtl/nes.v'
        src = replace(nes.read_text(), '.paused            (freeze_clocks),',
                      '.paused            (corepause_active_delay),')
        nes.write_bytes(src.encode())
    else:
        assert target in ('debug','release')
        dst = OUT/target/'link'
        copytree(BASE/target/'link', dst, dirs_exist_ok=True)
        if target == 'debug':
            for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
                p = dst/'src'/name
                s = p.read_text()
                assert '1076' in s
                p.write_bytes(s.replace('1076','1077').encode())

if __name__ == '__main__':
    prepare(sys.argv[1])
