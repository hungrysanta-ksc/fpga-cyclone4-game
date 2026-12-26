# SPDX-License-Identifier: MIT
"""Shorten only the lifetime of a read-only tile input snapshot, not the display lease."""
from prepare_fps1371 import OUT as PRIOR, RTL, TREE, NAME, REPO, edit
import sys,shutil
BASE=PRIOR/'arm03'
OUT=PRIOR.parent/'nes-window1372'

def split_snapshot(board):
    """Apply only to audited single-owner, generation-checked, END-closed sources."""
    def check(name,*keys):
        raw=(board/name).read_text()
        assert all(k in raw for k in keys),name
    check('nes_live_joint.sv','nes_mixed_snapshot1067 #(','.can_start(snapshot_ready)',
          '.start_permitted(export_permitted204||reader_drained204)',
          '.ack_accept(native_ack_data[16]&&export_permitted204)',
          '.start_gen(native_generation+16\'d1),.retire_gen(retire_gen204)')
    check('nes_capture_lease201.sv','assign retire_permitted=valid_source&&reader_drained;',
          'if(retire_commit&&!bad_retire)waiting_display<=0;')
    check('nes_plan_batch206.sv','if(closed||retire_valid)nf<=1;',
          'RUN:if(tile_done)','ENDING:if(end_valid&&end_ready)begin state<=WAIT;closed<=1;',
          'assign plan_closed=closed&&!nc;')
    check('nes_source_tile192.sv','assign drained=chr_idle && rom_idle;')
    check('nes_chr_snapshot.sv','retire_gen==owner','modified<=discard || after_capture || changed;')
    check('nes_direct206.sv','assign retire_generation=eg;', '.end_generation(eg)')
    edit(board/'nes_live_joint.sv',
         ('.retire(retire_commit204 && retire_permitted204),.start_gen(',
          '''// END is accepted after the final tile. No new plan can enter
 // before EA. Only retire the matching shadow, even if END is still high
 // during the next capture. EA still owns output retirement and COMMIT.
 .retire(plan_closed204 && retire_permitted204),.start_gen('''))
def board(trial):
    dst=trial/TREE
    shutil.copytree(RTL/'fit/inputs',dst)
    split_snapshot(dst)
def arm(trial):
    for mode in ('release','debug'):
        target=trial/mode/'link'
        shutil.copytree(BASE/mode/'link',target)
        if mode=='release':continue
        src=target/'src'
        for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
            f=src/name
            d=f.read_bytes()
            for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                d=d.replace(key+b'1371',key+b'1372')
            assert d!=f.read_bytes()
            f.write_bytes(d)
        edit(src/'nes_native_runtime165.c',
            ('if(nes_board_id!=0xa7 && s->frames<=1008)ptrcache[751+s->frames]=now-prev;',
             '''/* Quantize endpoints before subtracting. Adjacent errors cancel
    * even across CYCCNT wrap. Bin maxima remain full precision. */
   if(nes_board_id!=0xa7 && s->frames<=2016){
    uint16_t gap=(uint16_t)((now>>11)-(prev>>11));
    memcpy((uint8_t *)(ptrcache+752)+2*(s->frames-1),&gap,2);
   }'''))
        for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    (arm if sys.argv[1].startswith('arm') else board)(OUT/sys.argv[1])
