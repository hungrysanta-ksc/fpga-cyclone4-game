# SPDX-License-Identifier: MIT
"""Replay Mesen CHR stores against the three collector admission policies."""
import json
from prepare_fps1377 import OUT,RTL,TREE,REPO
from prepare_fps1376 import RTL as PREVIOUS
from test_fps1372 import spi

def check(root):
    live=(root/TREE/'nes_live_joint.sv').read_text()
    frame=(root/TREE/'nes_native_frame201.sv').read_text()
    orig=(RTL/TREE/'nes_live_joint.sv').read_text()
    assert (root/TREE/'nes_chr_snapshot.sv').read_bytes()==(RTL/TREE/'nes_chr_snapshot.sv').read_bytes()
    assert (root/TREE/'nes_native_frame201.sv').read_bytes()==(PREVIOUS/TREE/'nes_native_frame201.sv').read_bytes()
    stores=json.loads((OUT/'capture/writes.json').read_bytes())
    mask=json.loads((OUT/'capture/mask.json').read_bytes())
    lines=[];edges=[]
    for sid,start in enumerate((846,3044)):
        seq=[r for r in stores if start<=r[0]<start+3]
        assert [r[1] for r in seq]==list(range(4096))
        prev=-1
        for fr,addr,value,dot,ppumask in seq:
            t=((fr-start)*89342+dot)*4
            assert prev<t<1<<20 and not ppumask
            lines.append(f'{t:05x}{addr:03x}{value:02x}')
            prev=t
        for fr,_,v,dot,_ in mask:
            if start<=fr<start+3:
                t=((fr-start)*89342+dot)*4
                edges.append(f"if(scene=={sid} && stamp>={t})native_display_mask=8'd{v};")
    fn=root/'bursts.hex'
    fn.write_text('\n'.join(lines)+'\n')
    old=(PREVIOUS/TREE/'nes_chr_snapshot.sv').read_text()
    tb=old.replace('module nes_mixed_snapshot1067','module prior1375')+'\n'+(REPO/'tools/burst_fps1377.sv').read_text()
    tb=tb.replace('SOURCE','pins.txt').replace('ADMISSION',live[live.index(' reg seen1377'):live.index('nes_native_capture201 native_frame(')])
    tb=tb.replace('MASK_EDGES','\n'.join(edges))
    for k,board in [('GATE77',live),('GATE76',orig)]:
        tb=tb.replace(k,board.split('.ppu_ce(tap_ce && ')[1].split('),.rom_fault')[0])
    tb=tb.replace('FRAME;',frame.split('wire start=')[1].split(';')[0]+';')
    tb=tb.replace('BEGIN_EXPR',frame.split('assign capture_begin=')[1].split(';')[0])
    spi.run('burst',root/TREE,'burst1377',tb,'nes_chr_snapshot nes_capture_lease201',pins=fn,OUT=root)
    print('PASS burst',flush=True)
