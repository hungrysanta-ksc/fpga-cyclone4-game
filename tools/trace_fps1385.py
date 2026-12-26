# SPDX-License-Identifier: MIT
"""Replay KURO7 VBlank CHR writes with the same old-reader END offsets."""
from prepare_fps1385 import OUT,REPO,RTL,TREE
from test_fps1372 import spi
import json

def check(root,case):
    src=root/TREE
    tb=(REPO/f'tools/{case}_fps1385.sv').read_text()
    if case=='defer':
        w=json.loads((OUT/'capture/writes.json').read_bytes())
        blocks=[]
        for i,frame in enumerate((1466,2782,2876)):
            x=[r for r in w if r[0]==frame]
            assert len(x)==32
            lines=[f'{i}:begin']
            prev=x[0][3]
            for _,addr,v,dot,mask in x:
                assert addr<4096 and dot>=prev and mask&24
                if dot>prev:lines.append(f'repeat({(dot-prev)*4-1})tick();')
                lines.append(f'store_addr={addr};store_data={v};changed=1;tick();changed=0;')
                prev=dot
            lines.append(f'repeat({4*(89342+7*341+257-prev)-1})tick();end')
            blocks.append('\n'.join(lines))
        live=(src/'nes_live_joint.sv').read_text()
        assert 'snapshot_conflict || (refill1385 && !native_active)' in live
        assert 'release1035<=!reset && plan_closed204 && retire_permitted204;' in live
        f=(src/'nes_native_frame201.sv').read_text()
        tb=tb.replace('GATE_EXPR',live.split('.ppu_ce(tap_ce && ')[1].split('),.rom_fault')[0])
        tb=tb.replace('FRAME_EXPR',f.split('wire start=')[1].split(';')[0])
        tb=tb.replace('BEGIN_EXPR',f.split('assign capture_begin=')[1].split(';')[0])
        base=(RTL/TREE/'nes_chr_snapshot.sv').read_text()
        tb=base.replace('module nes_mixed_snapshot1067','module prior1382')+'\n'+tb.replace('STORES','\n'.join(blocks))
    spi.run(case,src,case+'1385',tb,'nes_chr_snapshot' if case=='defer' else 'nes_input_times1035',OUT=root)
    print('PASS',case,flush=True)
