"""Correct the immutable-CHR wire header and retain inner runtime errors on SD."""
import argparse
from shutil import copytree
from prepare_voyage1073 import replace
from package_voyage1073 import OUT as BASE

OUT = BASE.parent / 'nes-exrom1074'


def prepare_board():
    board = OUT / 'board'
    copytree(BASE / 'board', board, dirs_exist_ok=True)
    path = board / 'nes_live_joint.sv'
    source = path.read_bytes()
    before = b'assign chr_unchanged=1;'
    assert source.count(before) == 1
    path.write_bytes(source.replace(before, b'assign chr_unchanged=0;'))
    return board


def prepare_arm(mode):
    dest = OUT / mode / 'link'
    copytree(BASE / mode / 'link', dest, dirs_exist_ok=True)
    if mode == 'debug':
        for name in ('nes_menu_diagnostic.c', 'nes_checkpoint112.c', 'nes_budget210.c'):
            path = dest / 'src' / name
            source = path.read_text()
            assert '1073' in source
            source = source.replace('1073', '1074')
            if name == 'nes_menu_diagnostic.c':
                source = replace(source, 'w2=%lu\\n', 'w2=%lu rt=%u rx=%u video=%u\\n')
                source = replace(source, 'displayed_window[1]);',
                                 'displayed_window[1],native_runtime165.result,'
                                 'native_runtime165.receiver_error,native_runtime165.video_error);')
            path.write_text(source)
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('target', choices=('board', 'debug', 'release'))
    target = parser.parse_args().target
    print(prepare_board() if target == 'board' else prepare_arm(target))
