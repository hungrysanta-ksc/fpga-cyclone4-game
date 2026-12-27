# SPDX-License-Identifier: MIT
'''Rebuild JH with a source-phase guard for two-field OAM aliasing.'''
from pathlib import Path
import shutil
from prepare_boards1311 import edit, PROBES

OUT = PROBES/'nes-window1425/sai'
BASE = PROBES/'nes-window1424/jh01/jh'
TRIAL = 'phase02'


def prepare(trial=TRIAL):
    root = OUT/trial/'jh'
    shutil.copytree(BASE, root)
    top = root/'nes_live_joint.sv'
    edit(top, ('wire capture_begin611;', '''wire capture_begin611;
wire admit1425;
nes_sprite_phase1425 phase_guard(
 .clk(clk),.reset(reset || hold_core),.ppu_ce(tap_ce),
 .scanline(scanline),.dot(cycle),.fetch(native_obj_low && native_obj_valid),
 .started(capture_begin611),.admit(admit1425));'''),
         ('.ppu_ce(tap_ce && (scanline!=7 || cycle!=257 || !hold_core)),',
          '.ppu_ce(admit1425 && (scanline!=7 || cycle!=257 || !hold_core)),'))
    top.write_bytes(top.read_bytes()+b'\n'+Path(__file__).with_suffix('.sv').read_bytes())
    return root


def image(arm=OUT.parent/'arm04', trial=TRIAL):
    from unittest.mock import patch
    import image_cart1413 as fitted
    from play_cart1424 import OUT as previous
    root = OUT/trial/'jh'
    def contents(board):
        return {f.relative_to(board): f.read_bytes() for f in board.rglob('*') if f.is_file()}
    rtl = contents(root)
    old = contents(BASE)
    assert old == contents(previous/'sim01/jh')
    assert old.keys()==rtl.keys()
    assert {str(k) for k in rtl if old[k]!=rtl[k]} == {'nes_live_joint.sv'}
    status = fitted.check_sram
    def inactive(tree, fit, result):
        assert tree=='jh'
        status('v26',fit,result)
    with patch.multiple(fitted,OUT=OUT,TRIALS={'jh':trial},check_sram=inactive):
        return fitted.image('jh',trial,arm)


if __name__ == '__main__':
    import sys
    if sys.argv[1:]==['image']:
        image()
    else:
        print(prepare())
