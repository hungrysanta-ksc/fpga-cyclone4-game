# SPDX-License-Identifier: MIT
"""Mirror physical CHR stores only into an unleased shadow."""
from prepare_fps1375 import OUT as OLD, TREE,NAME,REPO,edit
import sys,shutil
BASE=OLD/'arm01'
RTL=OLD/'fit03'
OUT=OLD.parent/'nes-window1376'

def board(src):
    mem=src/'nes_checkpoint_memory.sv'
    live=src/'nes_live_joint.sv'
    snap=src/'nes_chr_snapshot.sv'
    assert 'assign chr_changed=wr;' in mem.read_text()
    assert 'wire [7:0] value=ppu ? ppu_data : cpu_data;' in mem.read_text()
    assert 'geometry_valid<=!snapshot_conflict' in (src/'nes_native_frame201.sv').read_text()
    edit(mem,('output wire [5:0] changed_group,','output wire [5:0] changed_group, output wire [12:0] store_addr,output wire [7:0] store_data,'),
         ('genvar i;', 'assign store_addr=ppu_address; assign store_data=ppu_data;\n genvar i;'))
    edit(live,('wire [5:0] changed_group;', 'wire [5:0] changed_group; wire [12:0] store_addr;wire [7:0] store_data;'),
         ('.changed_group(changed_group)', '.changed_group(changed_group),.store_addr(store_addr),.store_data(store_data)'),
         (' snapshot(.live_gen', ' snapshot(.store_addr(store_addr),.store_data(store_data),.live_gen'))
    s=snap.read_text()
    def rep(old,new):
        nonlocal s
        assert s.count(old)==1,old
        s=s.replace(old,new)
    rep('input wire display_valid','input wire display_valid,input wire [12:0] store_addr,input wire [7:0] store_data')
    rep('reg [WIDTH-1:0] scan,prior;', 'reg [WIDTH-1:0] prior;\n')
    rep(' reg [15:0] saved;', ' wire [WIDTH-1:0] scan=prior+valid_scan;\n reg [15:0] saved;')
    rep('Clean stays low from the first write through rescan.', 'A frozen write forces rescan. Free writes update both arrays.')
    rep('wire write_byte=copying && valid_scan && !held && !changed && !reset;',"""// A store wins over scan. Invalidate the synchronous read and
 // reissue prior on the next idle cycle, including collision at the end.
 wire mirror=SHARE_CLEAN && changed && !held;
 wire write_byte=!reset && (mirror || (copying && valid_scan && !held && !changed));""")
    rep('address=write_byte ? prior : read_addr[WIDTH-1:0];','address=held ? read_addr[WIDTH-1:0] : mirror ? store_addr[WIDTH-1:0] : prior;')
    rep('shadow[address]<=scan_data;', 'shadow[address]<=mirror ? store_data : scan_data;')
    rep('scan<=0;prior<=0;', 'prior<=0;')
    rep('clean<=0;modified<=1;', 'if(!mirror)clean<=0;modified<=1;')
    rep('if(collecting)conflict<=1;', '''if(collecting)begin
           conflict<=1;
           // This collector cannot commit. Never steal an older reader's
           // lease. Keep conflict asserted until the exporter discards.
           if(SHARE_CLEAN && !display_valid)begin
             held<=0;prior<=0;valid_scan<=0;copying<=1;
           end
         end''')
    rep('if(changed)begin scan<=0;copying<=1;valid_scan<=0;end','if(changed)begin valid_scan<=0;if(!SHARE_CLEAN)begin prior<=0;copying<=1;end end')
    rep("prior<=scan;scan<=scan+1'b1;valid_scan<=1;",'prior<=scan;valid_scan<=1;')
    rep('if(!clean || changed)begin copying<=1;valid_scan<=0;scan<=0;end','if(held && (!clean || changed))begin copying<=1;valid_scan<=0;prior<=0;end')
    snap.write_bytes(s.encode())

def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1375',key+b'1376')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        tune(s)
        for f in s.glob('nes_*.c'):f.touch()

def tune(s):
    # Dense OAM tail decompression ties up the 65816 while SEAL queues.
    # Send complete OAM in three DMA-sized chunks. Reuse op9 stays intact.
    f=s/'nes_native_sink165.c'
    d=f.read_text()
    # OAM boundary already used by checked tail reuse (112+432).
    # A 400-byte repeated body can stay encoded even at 2.625 MHz.
    # Exclude all 32 high bytes from the independent four-byte test.
    lo=d.index(' unsigned first=508;')
    hi=d.index('\n}',lo)
    d=d[:lo]+''' if(memcmp(b+112,b+116,396))
  return span(s,4,0,b,544);
 return packet(s,2,4,0,b,112)&&packet_wire(s,8,4,112,b+112,4,400)&&packet(s,2,4,512,b+512,32);'''+d[hi:]
    old='piece++]:span_piece'
    assert d.count(old)==1
    d=d.replace(old,'piece++]:section==4?(count>192?192:count):span_piece')
    f.write_bytes(d.encode())

if __name__=='__main__':
    root=OUT/sys.argv[1]
    if root.name.startswith('arm'):prepare(root)
    else:
        for rel in (TREE,'shared/191','shared/sh2u'):
            shutil.copytree(RTL/rel,root/rel)
            board(root/rel)
