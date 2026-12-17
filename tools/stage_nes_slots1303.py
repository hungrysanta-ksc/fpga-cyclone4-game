# SPDX-License-Identifier: MIT
"""Port the established primary OAM format to the NROM image, not to other boards."""
import sys
from shutil import copytree
from unittest.mock import patch
import stage_nes_slots1302 as prior
from prepare_cart1137 import primary_oam

ROOT=prior.ROOT.with_name('nes-window1303')
FINAL=ROOT/'final'
LINK=FINAL/prior.LINK.relative_to(prior.FINAL)

def board():
    b=ROOT/'nr0'
    copytree(ROOT.parent/'nes-cart1126/config-nr0/inputs',b)
    primary_oam(b)

def stage(mode):
    with patch.object(prior,'LINK',LINK),patch.object(prior,'FINAL',FINAL):
        prior.stage(mode)
    src=LINK/mode/'link/src'
    if mode=='debug':
        count=0
        for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
            old=data=f.read_bytes()
            for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                count+=data.count(prefix+b'1302')
                data=data.replace(prefix+b'1302',prefix+b'1303')
            if old!=data:
                f.write_bytes(data)
        assert count==7

if __name__=='__main__':
    if sys.argv[1]=='board': board()
    else:
        assert sys.argv[1]=='sense'
        stage(sys.argv[2])
