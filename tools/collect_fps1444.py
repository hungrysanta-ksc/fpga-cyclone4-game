# SPDX-License-Identifier: MIT
from command_fps1444 import OUT,OLD,collect
from unittest.mock import patch
import check_fps1443 as checks
import sys

def extract(stamp):
    src=OUT/f'menu{stamp}'
    if not (src/'dqk-updates.txt').exists():collect(stamp)
    root=OUT if stamp==790 else OUT/f'cancel{stamp}'
    if root!=OUT:
        import shutil
        if not (root/'m5f').exists():shutil.copytree(OUT/'m5f',root/'m5f')
    dest=root/'battle'
    dest.mkdir(exist_ok=True)
    for suffix in ('pins','updates'):
        name=f'dqk-{suffix}.txt'
        (dest/name).write_bytes((src/name).read_bytes())
    with patch.multiple(checks,OUT=root,PRIOR=root):
        checks.capture('boss',True)

if __name__=='__main__':extract(int(sys.argv[1]) if len(sys.argv)>1 else 790)
