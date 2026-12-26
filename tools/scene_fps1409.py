# SPDX-License-Identifier: MIT
"""Use 1408 reference seeds, with the 1409 board sources and a fresh workspace."""
import shutil
from board_fps1409 import OUT, BASE
from check_fps1408 import GAMES
import test_fps1408 as scene

def replay(key):
    scene.OUT=OUT
    game=key.split('-')[0].rstrip('0123456789')
    _,tree,_=GAMES[game]
    if not key.endswith('-boot'):
        cap=OUT/'ref'/key
        if not cap.exists():
            shutil.copytree(BASE/'ref'/key,cap)
    from images_fps1409 import trial
    case=trial(tree).name
    scene.replay(key,case,'live-'+case if tree=='fk' else 'live')
