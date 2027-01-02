# SPDX-License-Identifier: MIT
"""Continuous shared-ROM demand with the supplied VRC4d checkpoint."""
from rtl_fps1470 import OUT, REVIEW, slot, rom, CRC, run, config, CARTS, change, copytree
from test_fps1427 import stress
import json
import re


def sample(label, phase, board):
    root=OUT/label
    copytree(board,root/'v47',dirs_exist_ok=True)
    def adapt(tb):
        tb=config(tb,'vrc4d')
        tb=change(tb,'if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");','')
        tb=stress(phase,18)(tb)
        # Check ignored ppu_valid changes at bit resolution, not hex-nibble resolution.
        return change(tb,'%d %h %h %h %h','%d %b %h %h %h')
    run('slot',OUT=root,GAMES={'slot':('v47',CRC)},CARTS={'v47':CARTS['vrc4d']},
        seed=lambda _:slot(),rom=lambda _:rom(CRC),buttons=0,record_trace=True,
        pins_only=True,adapt=adapt,extra_output='slots.txt')
    raw=(root/'slot-vsim.log').read_text(errors='replace')
    clocks,issued,replies,visible=map(int,re.findall(r'^# FILL clocks=(\d+) grants=(\d+) replies=(\d+) visible=(\d+)',raw,re.M)[0])
    pairs=[list(map(int,row.split())) for row in (root/'slot-slots.txt').read_text().splitlines()]
    assert len(pairs)==replies and replies<=issued<=replies+1
    assert all(0<=a<b<=a+7 for a,b in pairs)
    assert all(x[1]<y[0] for x,y in zip(pairs,pairs[1:]))
    assert (visible==0)==(label=='prior')
    print(label,clocks,issued,replies,visible,flush=True)
    return dict(clocks=clocks,grants=issued,replies=replies,visible=visible,
                max_latency=max(b-a for a,b in pairs))


def verify():
    from test_fps1427 import pins
    results={}
    for label,phase in [('prior',1),('new1',1),('new2',2)]:
        board=REVIEW/'v47/board' if label=='prior' else OUT/'active/v47'
        result=sample(label,phase,board)
        if label!='prior':
            result.update(pins('slot',OUT/label,OUT/'prior'))
        results[label]=result
    (OUT/'supply.json').write_text(json.dumps(results,indent=2))


if __name__=='__main__':
    verify()
