# SPDX-License-Identifier: MIT
"""Create a standalone ARM trial to repeat the RAW-to-ordinary transition."""
from shutil import copytree
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]/'probes/nes-window1458'


def prepare(mode):
    dst=ROOT/'repeat'/mode/'link'
    copytree(ROOT/'aligned'/mode/'link',dst)
    path=dst/'src/nes_planner211.c'
    data=path.read_bytes()
    old=b'   if(offset+6>81)return fail(p,16);'
    assert data.count(old)==1
    guard=b'''   /* Repeat the return to BG mode 0, its map bank and layer mask.
    * At most 13 prior runs, this one line and two final runs. */
   if(!raw && index && index==p->patch_count && offset<=65 &&
      y==lines[index-1]+1u && n>y+1)n=y+1;
'''
    if b'\r\n' in data:guard=guard.replace(b'\n',b'\r\n')
    path.write_bytes(data.replace(old,guard+old))


if __name__=='__main__':
    for mode in ('debug','release'):prepare(mode)
