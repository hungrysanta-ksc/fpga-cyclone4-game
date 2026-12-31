# SPDX-License-Identifier: MIT
"""AXD. The asynchronously reset one-hot READY already excludes active_reset."""
from play_fps1470 import OUT
from prepare_boards1311 import edit
from shutil import copytree


def prepare(key):
    dest=OUT/'ready'/key
    copytree(OUT/key/'fit/inputs',dest)
    f=dest/'nes_rom_loader.sv'
    src=f.read_text()
    assert 'if(reset)phase<=16\'b1;' in src and 'else if(active_reset)phase<=16\'b1;' in src
    assert 'always @(posedge mem_clk or posedge reset)' in src
    edit(f,('assign check_loaded=!active_reset && !fault && phase[READY];',
            '''// READY clears asynchronously and remains clear through release.
 assign check_loaded=!fault && phase[READY];'''))


if __name__=='__main__':
    prepare('axd')
