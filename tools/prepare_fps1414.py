# SPDX-License-Identifier: MIT
"""AXD display pipeline. Release CHR at checked END and keep EA ownership."""
import sys,shutil
from prepare_boards1344 import OUT as AXD, TREE, NAME, edit, REPO
from arm_cart1413 import OUT as PREV
BASE=PREV/'arm02'
OUT=PREV.parent/'nes-window1414'
OLD=AXD/'trial01'
RTL=OUT/'edge'
ARM=OUT/'fast'
AXD_IDS=(0x82,0x9d,0xa4,0xad,0xb0)

def split_snapshot(b):
    def verify(file,*keys):
        text=(b/(file+'.sv')).read_text()
        for k in keys:
            assert k in text,(file,k)
    verify('nes_live_joint','nes_chr_snapshot snapshot(','.can_start(snapshot_ready)',
        '.start_permitted(export_permitted204||reader_drained204)',
        '.ack_accept(native_ack_data[16]&&export_permitted204)',
        ".start_gen(native_generation+16'd1),.retire_gen(retire_gen204)")
    verify('nes_capture_lease201','assign retire_permitted=valid_source&&reader_drained;',
           'if(retire_commit&&!bad_retire)waiting_display<=0;')
    verify('nes_plan_batch206','if(closed||retire_valid)nf<=1;', 'RUN:if(tile_done)',
           'ENDING:if(end_valid&&end_ready)begin state<=WAIT;closed<=1;',
           'assign plan_closed=closed&&!nc;', 'assign end_generation=plan_generation;')
    verify('nes_source_tile192','assign drained=chr_idle;')
    verify('nes_chr_snapshot','retire_gen==owner','modified<=after_capture|write_mask;',
           'assign idle=state!=READ1 && state!=READ2 && state!=SAMPLE && !response;')
    verify('nes_direct206','assign retire_generation=eg;', '.end_generation(eg)')
    edit(b/'nes_live_joint.sv',('.retire(retire_commit204 && retire_permitted204),.start_gen(',
         '''// END closes the generation to new tile readers. Gate the SRAM copy
 // on reader drain and its owner. The display lease and COMMIT still wait for EA.
 .retire(plan_closed204 && retire_permitted204),.start_gen('''))

def hold_gate(b):
    # END can be high for the whole display wait, including the next
    # capture edge. A stale owner tag is still present when held==0.
    edit(b/'nes_chr_snapshot.sv',
        ('discard || (retire && retire_gen==owner)', 'discard || (held && retire && retire_gen==owner)',2))

def board(target=RTL):
    assert target.name in ('early','edge')
    shutil.copytree(OLD/'fit/inputs',target/TREE)
    split_snapshot(target/TREE)
    if target.name=='edge':hold_gate(target/TREE)

def firmware(folder):
    for mode in ('debug','release'):
        dst=folder/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        s=dst/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                data=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    data=data.replace(key+b'1413',key+b'1414')
                assert data!=f.read_bytes()
                f.write_bytes(data)
        if folder.name!='control':
            # Limit /16 to the same high-traffic opcodes as MXR and M4B.
            edit(s/'nes_native165_bulk.inc',
                 ('The M4B, MXR and NROM','The AXD, M4B, MXR and NROM'),
                 ('bool host=(nes_board_id==0x95', '''bool host=(nes_board_id==0x82 || nes_board_id==0x9d ||
    nes_board_id==0xa4 || nes_board_id==0xad || nes_board_id==0xb0 ||
    nes_board_id==0x95'''))
        for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    for name in sys.argv[1:]:
        if name in ('early','edge'):board(OUT/name)
        elif name in ('fast','control'):firmware(OUT/name)
        else:raise ValueError(name)
