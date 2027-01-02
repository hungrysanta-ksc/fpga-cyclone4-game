# SPDX-License-Identifier: MIT
"""Derive blank-line consumers from the actually selected physical boards."""
from play_fps1470 import OUT, BASE
from rtl_fps1470 import KEYS
from arm_review1468 import table, CHIPS, edit
from shutil import copytree
from unittest.mock import patch
import check_review1468 as review
import json, re, sys

EXISTING = set(CHIPS) | {'mxr','v26','v47'}


def prepare(trial, extra):
    assert set(extra) <= set(KEYS)
    boards=EXISTING | set(extra)
    for mode in ['debug','release']:
        link=OUT/trial/mode/'link'
        copytree(BASE/'trial'/mode/'link',link,dirs_exist_ok=True)
        src=link/'src'
        if mode=='debug':
            for name,count in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1469','1470',count))
        ids={i:k for i,k in table(src).items() if k in boards}
        assert set(ids.values())==boards
        path=src/'nes_planner211.c'
        old=re.search(r'bool certified1467=[^;]+;',path.read_text())[0]
        assert {int(i,16) for i in re.findall('0x[0-9a-f]+',old)}=={i for i,k in ids.items() if k in EXISTING}
        mask=sum(1<<(i-124) for i in ids)
        data=','.join(hex(n) for n in mask.to_bytes(10,'little'))
        edit(path,(old,'''/* Only physical images qualified for the ordinary-line blank flag. */
 static const uint8_t blank1470[10]={'''+data+'''};
 unsigned id1470=(unsigned)nes_board_id-124u;
 bool certified1467=id1470<78 && (blank1470[id1470>>3]&(1u<<(id1470&7)));'''))
        for f in src.glob('nes_*.c'):f.touch()
        (OUT/trial/'selectors.json').write_text(json.dumps(ids,indent=2))


if __name__=='__main__':
    if sys.argv[1:] == ['trial']:
        prepare('trial',KEYS)
    elif sys.argv[1]=='final' and sys.argv[2] not in ('release','debug'):
        prepare('final',sys.argv[2:])
    else:
        with patch.object(review,'OUT',OUT):
            review.check(*sys.argv[1:])
