# SPDX-License-Identifier: MIT
"""Share the bounded CHR snapshot and only certify aligned pairs of groups."""
from pathlib import Path
import shutil
from prepare_fps1442 import OUT as PRIOR, ARM as BASE, MODES, IDS, edit, mirror
from prepare_fps1440 import connect_events
OUT=PRIOR.parent/'nes-window1443'
ARM=OUT/'trial'
SOURCES={'m5f':PRIOR/'m5f/fit/inputs',
         'diag':OUT.parent/'nes-cart1092/route-chrram/inputs',
         'retail':OUT.parent/'nes-cart1092/route-retail-chrram/inputs'}

def board(name):
    dst=OUT/name/name
    shutil.copytree(SOURCES[name],dst)
    f=dst/'nes_chr_snapshot.sv'
    if name!='m5f':
        mirror(dst)
        edit(f,(' input wire clk, reset,',' input wire [8:0] bg_lookup,output wire blank_bg,\n input wire clk, reset,'),
             (' assign we_n=reset || state!=WRITE;',""" assign we_n=reset || state!=WRITE;
 nes_blank_index1440 #(.AW(13)) index_bg(.clk(clk),.copy_byte(!we_n),
  .offset(bus_addr),.value(write_data),.lookup(bg_lookup),.blank(blank_bg));"""))
        with f.open('ab') as h:h.write(b'\n'+Path(__file__).with_name('nes_blank1440.sv').read_bytes())
        edit(dst/'nes_live_joint.sv',
             ('nes_chr_snapshot snapshot(.fine_receipt',"""wire blank_bg;
 nes_chr_snapshot snapshot(.bg_lookup(ppumem_addr[12:4]),.blank_bg(blank_bg),.fine_receipt"""),
             ('native_frame(.snapshot_conflict(', 'native_frame(.blank_bg(blank_bg),.snapshot_conflict('))
        connect_events(dst)
    # Both the live PPU and the save/clear port use the physical write address.
    edit(dst/'nes_checkpoint_memory.sv',('output wire [5:0] changed_group','output wire [6:0] changed_group'),
         ('changed_group=ppu_address[12:7]','changed_group=ppu_address[12:6]'))
    edit(dst/'nes_live_joint.sv',('wire [5:0] changed_group;', 'wire [6:0] changed_group;'))
    edit(f,('input wire [5:0] changed_group,','input wire [6:0] changed_group,'),
         ('changed_page=changed_group[5:3]','changed_page=changed_group[6:4]'),
         ('reg pending_region,brief;', '''reg pending_region,brief,upper,both,half_run;
 // A single half needs 64 bytes. Coalesce the two halves while held.
 wire [5:0] group128=changed_group[6:1];'''),
         ('region==changed_group','region==group128'),
         ('else if(enqueue)begin region<=changed_group;pending_region<=1;end',
          '''else if(enqueue)begin
     region<=group128;pending_region<=1;
     upper<=changed_group[0];
     both<=pending_region && (both || upper!=changed_group[0]);
   end'''),
         ('reg seen,mixed;', 'reg seen,mixed,pair_seen;'),
         ('if(seen && group_id!=changed_group)mixed<=1;\r\n   group_id<=changed_group;seen<=1;',
          '''if(seen && group_id[5:1]!=group128[5:1])mixed<=1;
   pair_seen<=seen && (pair_seen || group_id[0]!=group128[0]);
   group_id<=group128;seen<=1;'''),
         ("narrow?{2'b0,group_id}", "narrow?{1'b0,pair_seen,group_id[5:1],group_id[0] && !pair_seen}"),
         ("scan_addr<={region,7'd0};state<=FETCH;", "scan_addr<={region,upper && !both,6'd0};half_run<=!both;state<=FETCH;"),
         ('if(brief && (&scan_addr[6:0]))scan_addr[9:0]<=0;', 'if(brief && (&scan_addr[5:0]) && (half_run || scan_addr[6]))scan_addr[9:0]<=0;'),
         ('((&scan_addr[6:0]) && (brief || &scan_addr[9:7]))', '((&scan_addr[5:0]) && (brief ? (half_run || scan_addr[6]) : (&scan_addr[9:6])))'))
    edit(dst/'nes_native_compact181.sv',(' || row_fine==0 || row_fine!=last_fine+3\'d1', ' || row_fine!=last_fine+3\'d1'))

def prepare_arm():
    for mode in MODES:
        link=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        src=link/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1442','1443',n))
        edit(src/'nes_native165.c',('nes_board_id!=0x84 && nes_board_id!=0xb5',
             'nes_board_id!=0x84 && nes_board_id!=0xb5 && nes_board_id!=0x7d && nes_board_id!=0xc1'))
        edit(src/'nes_planner211.c',
             ('(nes_board_id==0xbf || (nes_board_id>=0xaa && nes_board_id<=0xac) || (unsigned)(nes_board_id-0xb8)<=1 || (unsigned)(nes_board_id-0x97)<=1) && prior_fine<8',
              '!wave && prior_fine<8'))
        edit(src/'nes_native_sink165.c',('bool reuse=same&&(p->objects || !r->map_upload)&&p->objects<=112/4&&s->displayed',
             '''/* Unchanged palette and all 432 tail bytes are certified by
  * both bank ACKs. The first 28 entries always travel literally.
  * Larger OAM lists may share a stable tail only on a settled map. */
 bool reuse=same&&(!r->map_upload || (p->objects && p->objects<=112/4))&&s->displayed'''))
        for f in src.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    import sys
    if 'arm' in sys.argv:prepare_arm()
    else:
        for name in SOURCES:board(name)
