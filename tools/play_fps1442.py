# SPDX-License-Identifier: MIT
"""Replay post-start NES states against both new FPGA trees, then both ARM builds."""
import shutil
import subprocess
from pathlib import Path
import sys
from unittest.mock import patch
import test_cart1413 as rtl
import check_cart1413 as arm
import seed_n19_cart1413 as namco
from prepare_fps1442 import OUT,ARM
from play_cart1413 import OUT as REF,rom
from zlib import crc32
from play_cart1413 import CARTS

GAMES={'dds2':('4200','dds24200'),'ff':('3010','dqk')}


def run(game):
    stamp,key=GAMES[game]
    name=rtl.GAMES[game][1]
    assert crc32(rom(game).read_bytes())==CARTS[game]
    ref=OUT/'ref'/(game+stamp)
    ref.mkdir(parents=True,exist_ok=True)
    for f in ('state','events'):
        shutil.copyfile(REF/'ref'/ref.name/f,ref/f)
    with patch.object(rtl,'OUT',OUT),patch.object(namco,'WORK',OUT),patch.dict(rtl.TRIAL,{game:name}):
        rtl.replay(f'{game}:{stamp}:play')
    root=OUT/'play'
    for f in (OUT/name/name).rglob('*'):
        if f.is_file():
            assert f.read_bytes()==(root/name/f.relative_to(OUT/name/name)).read_bytes()
    for suffix in ('-gameplay.bin','-pins.txt'):
        assert (root/(key+suffix)).read_bytes()==(REF/('sim3' if game=='dds2' else 'sim2')/(key+suffix)).read_bytes()
    print('PASS NES gameplay, STOP, reload, reference pins and slot',game,flush=True)


if __name__=='__main__':
    for game in GAMES:
        if 'reference' in sys.argv:
            from scenes_cart1413 import SCENES
            stamp,keys=SCENES[game]
            dest=OUT/'mesen'
            subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('play_cart1413.py')),
                            str(stamp),game,'--script',keys,'--output',str(dest)],check=True)
            for f in ('events','state'):
                rel='ref/'+game+str(stamp)+'/'+f
                assert (REF/rel).read_bytes()==(dest/rel).read_bytes(),rel
        elif 'boot' in sys.argv:
            with patch.object(arm.linked,'GAMES',rtl.GAMES),patch.object(arm.linked,'rom',rom):
                arm.linked.check(ARM,game,trace=True)
        elif 'arm' in sys.argv:
            with patch.object(arm,'OUT',OUT):
                arm.saves(ARM,game,'play/'+GAMES[game][1])
        else:
            run(game)
