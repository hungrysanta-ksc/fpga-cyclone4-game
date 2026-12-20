# SPDX-License-Identifier: MIT
"""Reuse the six 1331 control streams, add horizontal MMC3."""
import json,shutil
from unittest.mock import patch
import play_boards1331 as vertical
import play_cart1105 as horizontal
import streams_boards1331 as streams
from play_cart1102 import capture
from prepare_boards1335 import OUT

CAP=OUT/'captures'
CARTS=dict(vertical.CARTS,m4sh=horizontal.CARTS['m4sh'])
GAMES=dict(vertical.GAMES,gargoyle=horizontal.GAMES['gargoyle'])
SAVE=('gargoyle','cup','usa')


def rom(key):
    return horizontal.rom(key) if key=='gargoyle' else vertical.rom(key)


if __name__=='__main__':
    for sub in (CAP,CAP/'following',OUT/'streams'):sub.mkdir(exist_ok=True)
    records=json.loads((vertical.OUT/'streams/report.json').read_text())
    shutil.copytree(vertical.CAP/'extra',CAP/'extra',dirs_exist_ok=True)
    for key in vertical.GAMES:
        for path in (key+'.trace','following/'+key+'.png'):
            shutil.copyfile(vertical.CAP/path,CAP/path)
        shutil.copyfile(vertical.OUT/'streams'/(key+'.txt'),OUT/'streams'/(key+'.txt'))
    for frame,path in ((3900,CAP),(3901,CAP/'following')):
        capture('gargoyle',frame,OUT=path,rom=rom,disable_db=True)
    with patch.multiple(streams,OUT=OUT,GAMES=GAMES,CARTS=CARTS,rom=rom):
        records['gargoyle']=streams.collect('gargoyle')
    (OUT/'streams/report.json').write_text(json.dumps(records,indent=2))
