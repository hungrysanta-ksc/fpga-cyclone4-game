# SPDX-License-Identifier: MIT
"""Cold CPU execution, including mapper contention, for local MMC3 test ROMs."""
from pathlib import Path
import sys, shutil
from test_cart1102 import run
from play_cart1424 import rom, OUT

BASE=OUT.parent/'nes-window1361/trial01/m36'
ROOT=OUT.parent/'nes-window1425/astro'

def board(trial='primary'):
    from prepare_cart1137 import primary_oam
    from prepare_boards1311 import edit
    dst=ROOT/trial/'m36'
    shutil.copytree(BASE,dst)
    primary_oam(dst)
    if trial in ('sprite','overlay'):
        # During sprite fetch, a BG-only toggle leaves both rendering
        # and OBJ enabled. The two BG prefetches start at dot 321.
        edit(dst/'nes_native_planes165.sv',
             ("scanline<231 && dot>=257)", "scanline<231 && dot>=257 && (dot>=321 || !previous_render[1] || !display_mask[4]))"))
        edit(dst/'nes_native_raster181.sv',
             ("wire changed=palette_count==0 ||", "wire only_obj=(line_mask & 8'hf9)==8'h10;\n wire changed=palette_count==0 ||"),
             ("(line_mask[3] && (line_palette", "((line_mask[3] || only_obj) && (line_palette"),
             ("display_mask!=8'h10", "(display_mask & 8'hf9)!=8'h10"),
             ("(!line_mask[3] && non_backdrop)", "(!line_mask[3] && !only_obj && non_backdrop)"),
             ("line_mask[4] && line_mask[3],line_mask[3],(line_mask[3] ? line_mask[2:1] : 2'b00)",
              "line_mask[4],line_mask[3],(line_mask[3] ? line_mask[2:1] : {only_obj && line_mask[2],1'b0})"))

    if trial == 'overlay':
        # A complete set of 33 BG fetches may be electrically present
        # while PPUMASK hides BG. Never allocate a map for these rows.
        edit(dst/'nes_native_raster181.sv',
             ("assign blank_no_fetch=((line_mask & 8'hf9)==0 && !row_bad && !non_backdrop);",
              "assign blank_no_fetch=!row_bad && (only_obj || ((line_mask & 8'hf9)==0 && !non_backdrop));"))
        edit(dst/'nes_native_compact181.sv',
             ("wire empty_row=blank_no_fetch && column==0;",
              "wire empty_row=blank_no_fetch && (column==0 || column==33);"))
    edit(dst/'board.qsf',('NUM_PARALLEL_PROCESSORS 4','NUM_PARALLEL_PROCESSORS 2'))

def image(arm,trial='primary'):
    from package_boards1311 import image as pack
    from package_boards1320 import ports, paths
    from package_boards1362 import inputs
    dst=ROOT/trial
    src,old=inputs(dst/'m36'),inputs(BASE)
    assert src==inputs(dst/'fit/inputs') and src.keys()==old.keys()
    assert {p for p in src if src[p]!=old[p]}=={
        'board.qsf','rtl/ppu.sv','rtl/nes.v','nes_probe.sv','nes_live_joint.sv',
        'nes_native_capture201.sv','nes_native_frame201.sv','nes_native_planes165.sv',
        'nes_native_compact181.sv'} | ({'nes_native_raster181.sv'} if trial in ('sprite','overlay') else set())
    assert ports(dst/'fit')==ports(BASE.parent/'fit') and paths(dst/'fit')==paths(BASE.parent/'fit')
    return pack(arm.resolve(),dst,tree='m36',filename='nes-m36.bi3')

def replay(key, trial='old', frames=8):
    target=ROOT/trial
    target.mkdir(parents=True,exist_ok=True)
    if not (target/'m36').exists():shutil.copytree(BASE,target/'m36')
    def adapt(tb):
        cfg=".wide(1'b1),.tv_small(1'b0),.tv_horizontal(1'b0),"
        for start in ('nes_probe core(','nes_rom_early service('):
            assert tb.count(start)==1
            tb=tb.replace(start,start+cfg)
        tb=tb.replace(".fill_request(1'b0)",".fill_request(!boot_hold && !fill_pending)")
        tb=tb.replace('integer cpu_reads=0,', 'int fields=0, fill_reads=0; bit vector=0; integer cpu_reads=0,')
        tb=tb[:tb.index(' $readmemh("slot.hex",checkpoint);')]+"""
 @(negedge clk);reset=1;
 repeat(8)@(negedge clk);reset=0;
 repeat(44000)@(negedge clk);boot_hold=0;tracking=1;
 wait(fields==@N@);
 if(cpu_reads<256 || !chr_reads || fill_reads<64 || !vector)$fatal(1,"coverage");
 $display("PASS reset vector and 256 ROM reads. Frames=%0d PRG=%0d CHR=%0d fill=%0d",fields,cpu_reads,chr_reads,fill_reads);
 $finish;
end
always @(posedge clk)if(!core_reset && !boot_hold)begin
 if(fill_ready)fill_pending<=1;
 if(fill_reply)begin fill_pending<=0; fill_index<=fill_index+1;fill_reads++;end
 if(core.rom_cpu_sample && ca==25'h7fffc) vector=1;
 if(ce && line_no==240 && dot==1)begin
   fields++;
   $display("Frame %0d cpu=%0d chr=%0d fill=%0d mask=%h pc=%h",fields,cpu_reads,chr_reads,fill_reads,core.native_display_mask,core.core.cpu.ss_1_back[15:0]);
   $fflush();
 end
 if(service.fault_trigger)
  $display("DEADLINE frame=%0d line=%0d dot=%0d ca=%h pa=%h context=%h pc=%h",fields,line_no,dot,ca,pa,service.fault_context,core.core.cpu.ss_1_back[15:0]);
end
initial begin repeat((@N@+1)*400000)@(posedge clk);$fatal(1,"timeout");end
endmodule
""".replace('@N@',str(frames))
        (target/'probe.sv').write_text(tb)
        return tb
    run(key,OUT=target,GAMES={key:('m36',0)},CARTS={'m36':(0x7c,19,18,1)},
        seed=lambda _:bytes(21264),rom=rom,adapt=adapt,boot_only=True,buttons=0)
if __name__=='__main__':
    if sys.argv[1]=='board':board(sys.argv[2])
    elif sys.argv[1]=='image':print(image(Path(sys.argv[2]),sys.argv[3]))
    else:replay(sys.argv[1],sys.argv[2],int(sys.argv[3]))
