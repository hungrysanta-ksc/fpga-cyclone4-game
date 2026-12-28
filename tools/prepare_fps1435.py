# SPDX-License-Identifier: MIT
"""Pair M5U with checked 32-word columns, including both early and final DMA."""
import json
import shutil
import sys
from prepare_fps1434 import ARM as BASE, OUT as PRIOR, RTL as OLD, TREE, NAME, MODES, edit
from build_ff3_menu_client import LOADER_SOURCE, build
from build_nes_trace_replay import Code

OUT=PRIOR.parent/'nes-window1435'
ROUTED=OUT/'direct02'
RTL=OUT/'direct03'
ARM=OUT/'motion'
SOURCE=PRIOR.parent/'nes-ff3-1050/client'


def board(unrolled=True):
    root=RTL if unrolled else ROUTED
    target=root/TREE
    program=bytes.fromhex((OLD/TREE/'sink-program.hex').read_text())
    assert program[:5120]==bytes.fromhex((SOURCE/'sink-program.hex').read_text())[:5120]
    assert set(program[0x1a20:])=={255}
    b=bytearray((SOURCE/'body.bin').read_bytes())
    labels=json.loads((SOURCE/'labels.json').read_text())
    def patch(start,end,data,pad=0):
        assert len(data)<=end-start
        b[start-8192:end-8192]=data.ljust(end-start,bytes([pad]))
    def emit(c,s):
        c.emit(*bytes.fromhex(s))
    def js(c,label):
        return b'\x22'+c.labels[label].to_bytes(3,'little')
    c=Code(0x9a20)
    # Same serial and opposite-bank checks. The first page starts at 0.
    c.label('identity')
    head=bytes(b[0x176b:0x17dd])
    for old,new,n in [('c90008','c90000',2),('c93600','c94800',1),
                      ('c96400','c98800',1),('a9c005','a90008',1)]:
        assert head.count(bytes.fromhex(old))==n
        head=head.replace(bytes.fromhex(old),bytes.fromhex(new))
    c.emit(*head)
    emit(c,'18 6b ea 38 6b ea')
    patch(0x376b,0x3777,js(c,'identity')+bytes.fromhex('b0034ca3384caf27'))
    # $7f7400..747f lies above the scroll/raw region and below bank 1.
    # Independent 64-byte descriptors cannot merge. Restore VMAIN immediately.
    c.label('issue')
    emit(c,'e220 ad0343 c974')
    c.branch(0xd0,'normal')
    emit(c,'a981 8d1521 a901 8d0b42 a980 8d1521 c220 6b')
    c.label('normal')
    emit(c,'a901 8d0b42 c220 6b')
    for at,end in [(0x2c00,0x2c09),(0x36a9,0x36b0)]:
        assert b[at-8192:end-8192].startswith(bytes.fromhex('e220a9018d0b42'))
        patch(at,end,js(c,'issue'),0xea)
    # Reserve the whole left page, rejecting any duplicate row.
    a=Code(0x38a3)
    emit(a,'ad1013 0d1213')
    a.branch(0xd0,'bad')
    emit(a,'a9ffff 8d1013 8d1213 ae5412 9db013 9db213')
    emit(a,'a90008 8d3412 8d8410 a20400 38 4c0825')
    a.label('bad')
    emit(a,'4caf27')
    patch(0x38a3,0x38eb,a.finish())
    assert b[0x17ff:0x1802]==bytes.fromhex('c96400')
    b[0x1800]=136
    a=Code(0x3825)
    a.label('cell')
    # X includes the packet header + identity. DBR=$7f.
    emit(a,'bf000040 917a 9de873')
    a.label('column_written')
    emit(a,'d17a')
    a.branch(0xd0,'damage')
    emit(a,'dde873')
    a.branch(0xd0,'damage')
    emit(a,'e8e8 9818694000a8 c90008')
    a.branch(0x90,'cell')
    emit(a,'8660')
    a.branch(0x80,'service_col')
    a.label('damage')
    emit(a,'ab4caf27')
    a.label('omit')
    if unrolled:
        # Compare every omitted word without a per-group counter, restoring
        # DBR and checking STOP after each column at the original service call.
        c.label('compare')
        c.emit(0xaa)
        for base in (0,16):
            if base:
                c.branch(0x80,'last16')
                c.label('different')
                emit(c,'38 6b')
                c.label('last16')
            for row in range(base,base+16):
                c.absolute(0xbd,0x5000+64*row)
                c.absolute(0xdd,0xd000+64*row)
                c.branch(0xd0,'different' if row<16 else 'different2')
        emit(c,'18 6b')
        c.label('different2')
        emit(c,'38 6b')
        a.emit(*js(c,'compare'))
        a.branch(0xb0,'damage')
        labels.pop('four')
    else:
        emit(a,'aa a00800')
        a.label('four')
        for row in range(4):
            a.absolute(0xbd,0x5000+64*row)
            a.absolute(0xdd,0xd000+64*row)
            a.branch(0xd0,'damage')
        emit(a,'8a18690001aa88')
        a.branch(0xd0,'four')
    a.label('service_col')
    emit(a,'ab4c8a38')
    patch(0x3825,0x388a,a.finish())
    for i in (0x181c,0x1820):
        b[i+1]=a.labels['omit']-(0x2000+i+2)
    for name,addr in a.labels.items():
        labels[name]=0x7e0000+addr
    d=Code(0x3777)
    emit(d,'a94000 8574 a90074 8570 ad3410')
    d.branch(0xf0,'first')
    emit(d,'a900a0')
    d.branch(0x80,'dst')
    d.label('first')
    emit(d,'a90060')
    d.label('dst')
    emit(d,'1865688572 206129')
    d.branch(0x90,'bad')
    emit(d,'a560 c95800')
    d.branch(0xf0,'done')
    emit(d,'a94074 8570 e672 e672 206129')
    d.branch(0x90,'bad')
    d.label('done')
    emit(d,'4c5a27')
    d.label('bad')
    emit(d,'4caf27')
    patch(0x3777,0x37e3,d.finish())
    patch(0x38a0,0x38a3,bytes.fromhex('4c7737'))
    overlay=c.finish()
    assert len(overlay)<0x1e0
    client=root/'client'
    build(LOADER_SOURCE,client,bytes(b),labels,compact_mvn=True,minimum=2,short_pairs=True)
    free=json.loads((client/'build.json').read_text())['physical_free_B']
    assert free>=0
    image=bytes.fromhex((client/'sink-program.hex').read_text())
    assert len(image)==5120 and image[-64:]==program[5056:5120]
    image+=program[5120:0x1a20]+overlay+program[0x1a20+len(overlay):]
    shutil.copytree(OLD/'fit/inputs',target)
    (target/'sink-program.hex').write_text(''.join(f'{v:02x}\n' for v in image),newline='\n')
    shutil.copyfile(target/'sink-program.hex',client/'sink-program.hex')
    print('receiver free',free,'overlay',len(overlay))


def arm(trial):
    for mode in MODES:
        dst=OUT/trial/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        src=dst/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1434','1435',n))
        edit(src/'nes_resident211.h',('#include "nes_plan191.h"', '''#include "nes_plan191.h"
/* Physical receiver ABI. Enable only on images with both DMA paths. */
#define LEFT1435 (nes_board_id==0x84 || nes_board_id==0xb5)'''))
        edit(src/'nes_planner211.c',
             ('if((unsigned)(at-2048)<1536)', 'if(LEFT1435 ? at<2048 : (unsigned)(at-2048)<1536)'),
             ('memcpy(dest,src,64);','''if(LEFT1435)nes_changes1278=UINT32_MAX;
     memcpy(dest,src,64);'''))
        sink=src/'nes_native_sink165.c'
        edit(sink,
             ('h->keep=nes_board_id==0x95;', 'h->keep=nes_board_id==0x95 || LEFT1435;'),
             ('out[2]=2048;', 'out[2]=LEFT1435?0:2048;'),
             ('y<(nes_board_id==0x95?24:23)', 'y<(LEFT1435?32:24)'),
             ('bool rows1433(','''/* Only defer a prefix while the union of the last committed
 * delta and this partial delta can still fit one checked strip. */
static bool defer1435(const struct nes_native_sink165 *s){
 if(!LEFT1435 || !maps869.keep || s->serial<=2 || s->disable_column ||
    s->map_next || (uint32_t)maps869.issued1433)return false;
 uint32_t cols=maps869.differing|nes_changes1278;
 return !cols || (cols>>__builtin_ctz(cols))<=3;
}
bool rows1433('''),
             ('if(row>29 || s->serial', 'if(defer1435(s) || row>29 || s->serial'),
             ('mask&=~maps869.issued1433;', '''if(early==1 && defer1435(s))return true;
 mask&=~maps869.issued1433;'''),
             ('if(s->map_next && s->map_next<32 && !s->plan->sent && s->plan->count>=8', '''if((uint32_t)rows && defer1435(s) && s->plan && s->plan->window &&
     __builtin_popcount((uint32_t)rows)>=24){
   uint16_t buf[68];
   unsigned n=right_packet869(&maps869,(const mapword869 *)p->map,s->serial,buf);
   if(n){
    struct nes_plan200 *q=s->plan;
    /* Final BG row reached. Start production before the checked map
     * head. Neither a request nor packet credit commits the bank. */
    if(!q->sent && q->count && !q->bulk_pending && !q->bulk_valid &&
       !nes_plan549_first(q))return fail(s,5);
    if(!packet(s,26,2,0,(const uint8_t *)buf,n))return false;
    maps869.issued1433|=UINT32_MAX;
    s->map_next=32;s->map_pair683=false;
    return true;
   }
  }
  if(s->map_next && s->map_next<32 && !s->plan->sent && s->plan->count>=8'''))
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    if sys.argv[1] in ('routebase','board'):
        board(sys.argv[1]=='board')
    elif sys.argv[1]=='motion':
        arm('motion')
    elif sys.argv[1]=='image':
        import image_cart1413 as pkg
        pkg.OUT=OUT
        pkg.TRIALS[TREE]=RTL.name
        pkg.image(TREE,RTL.name,arm=ARM)
