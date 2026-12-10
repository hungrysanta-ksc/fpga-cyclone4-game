"""Allow the Voyage collector's verified backdrop rows in the ARM display plan."""
import sys
from shutil import copytree

from prepare_voyage1073 import replace
from prepare_voyage1074 import OUT as BASE

OUT = BASE.parent / 'nes-exrom1075'


def prepare(mode):
    assert mode in ('debug','release')
    dest = OUT/mode/'link'
    copytree(BASE/mode/'link',dest,dirs_exist_ok=True)
    src = dest/'src'
    planner = src/'nes_planner211.c'
    planner.write_text(replace(planner.read_text(),
        'if(!NES_PATTERN_RAM||(s->rows[y]>>3)',
        'if((!NES_PATTERN_RAM && nes_board_id!=0x8c)||(s->rows[y]>>3)'))
    if mode=='debug':
        for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
            path = src/name
            text = path.read_text()
            assert '1074' in text
            path.write_text(text.replace('1074','1075'))


if __name__=='__main__':
    prepare(sys.argv[1])
