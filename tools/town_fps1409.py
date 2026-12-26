# SPDX-License-Identifier: MIT
"""Exercise both linked save paths on a fresh, post-boot FK town checkpoint."""
from saves_fps1408 import saves
from board_fps1409 import OUT
from images_fps1409 import ARM,trial

if __name__=='__main__':
    live=OUT/('live-'+trial('fk').name)
    saves(ARM,'chaos',(live/'chaos3520-gameplay.bin').read_bytes())
