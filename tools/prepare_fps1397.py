# SPDX-License-Identifier: MIT
from prepare_fps1396 import OUT as LAST,BASE,RTL as PRIOR,REPO,TREE,NAME,edit,sys,shutil
OUT=LAST.parent/'nes-window1397'
RTL=OUT/'fit01'
def prepare(root):
    for rel in (TREE,'shared/191','shared/sh2u'):
        src=root/rel
        shutil.copytree(PRIOR/rel,src)
        p=src/'nes_chr_snapshot.sv'
        # Only share an identical shadow. A new reader still uses the old
        # display lease. No release or write access is implied by idle.
        s=p.read_text()
        start=s.index(' // While the old snapshot')
        end=s.index(' assign can_start=',start)
        s=s[:start]+''' // A clean snapshot may back two consecutive geometries. Freeze the
 // old display bytes and tag until EA. A write invalidates clean and
 // forces repair. No discard is permitted through a live display lease.
 wire borrow=SHARE_CLEAN && display_valid && !collecting &&
             (retire && retire_gen==owner || (idle1397 && !response && !read_req));
'''+s[end:]
        s=s.replace('clk,reset,changed,start,collecting,discard,retire,','clk,reset,changed,start,collecting,discard,retire,idle1397,').replace('input wire idle1397','idle1397')
        assert 'retire,idle1397,' in s
        p.write_bytes(s.encode())
        edit(src/'nes_live_joint.sv',(' snapshot(', ' snapshot(.idle1397(reader_drained204),'))
        edit(src/'nes_input_times1035.sv',
             ("state==RELEASED ? age : 7'd127", "state==RELEASED ? (age[6]?7'd63:age) : 7'd127"),
             ('if(pop)begin', '''if(released && state==CAPTURING && !started && to_start==127)
     to_start<={1'b1,age[6]?6'd63:age[5:0]};
   if(pop)begin'''))
if __name__=='__main__':prepare(RTL)
