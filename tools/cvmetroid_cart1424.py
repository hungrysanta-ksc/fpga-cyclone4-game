# SPDX-License-Identifier: MIT
"""Replay Metroid using the 1092 TB fit inputs still shipped in 1423."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import sys

from play_cart1424 import OUT,REPO,rom
from test_cart1102 import seed,run
from test_boards1311 import change

TB = OUT.parent/'nes-cart1092/route-tb/inputs'


def verify_source():
    # Recompute the original package_cart1092.board source digest. 1070's
    # old fit directory no longer contains the actual RTL.
    files = {p.relative_to(TB).as_posix():sha256(p.read_bytes()).hexdigest()
             for p in TB.rglob('*') if p.suffix in ('.sv','.v','.vhd','.hex','.mif','.qsf','.sdc','.qip')}
    proof = json.loads((REPO/'analysis/nes-cart1092.json').read_bytes())
    assert sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()==proof['boards']['tb']['source_hash']


def image(key, root):
    capture = OUT/'ref'/key
    raw = (capture/'state').read_bytes()
    (root/(key+'.trace')).write_bytes(raw[:-1024]+b'\x89PNG')
    state = seed(key,OUT=root)
    regs = [12,0,0,0]
    shift = 16
    for _,addr,value in struct.iter_unpack('<HHB',(capture/'events').read_bytes()):
        if addr<0x8000:
            continue
        if value&128:
            shift = 16
            regs[0] |= 12
        else:
            full = shift&1
            shift = (shift>>1)|((value&1)<<4)
            if full:
                regs[(addr>>13)&3] = shift
                shift = 16
    assert shift==16 and regs==list(map(int,raw.split(b'\n',1)[0].split()[19:23]))
    state[20] &= ~8
    word = (shift<<20) | sum(v<<(5*i) for i,v in enumerate(regs))
    struct.pack_into('<QQ',state,264,word,0)
    assert len(state)==21264
    return state


def replay(case):
    game,stamp,folder = case.split(':')
    assert game=='metroid' and stamp.isdigit() and folder.isalnum()
    verify_source()
    key = game+stamp
    root = OUT/folder
    root.mkdir(exist_ok=True)
    # m1 selects MMC1 CHR RAM in the shared Verilog bench.
    shutil.copytree(TB,root/'m1')
    state = image(key,root)
    def adapt(tb):
        for check in ('if(loads!=WORDS)','if(saves!=WORDS'):
            tb = change(tb,check,'''if(core.core.multi_mapper.mapper_state!==checkpoint[33])
    $fatal(1,"MMC1 register or serial latch mismatch");
  '''+check)
        return tb
    run(key,OUT=root,GAMES={key:('m1',0)},CARTS={'m1':(0x8a,17,13,0)},
        seed=lambda _:state,rom=lambda _:rom(game),adapt=adapt,buttons=0)


if __name__=='__main__':
    replay(sys.argv[1])
