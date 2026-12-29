# SPDX-License-Identifier: MIT
"""1442. Keep the 1441 blank index downstream of the actual SRAM strobe."""
import shutil
from prepare_fps1441 import ARM as BASE, OUT as PRIOR, MODES, IDS, edit

OUT=PRIOR.parent/'nes-window1442'
ARM=OUT/'trial'
SOURCES={k:PRIOR/k/'fit/inputs' for k in ('m5f','n19r')}


def audio(dst):
    edit(dst/'cart_nrom.sv',("assign audio=bank[12][6] ? audio_in : audio_in-{{3{dac[7]}},dac,5'b0};",
"""// Unsigned inverted APU, biased signed expansion DAC. Both terms
// occupy at most half the range. Silence and mute share the same bias.
wire [7:0] wave_level=bank[12][6] ? 8'd128 : {~dac[7],dac[6:0]};
// 225 * 96 / (10475 / 2) gives 12.3 dB for one full square.
wire [9:0] level3={1'b0,~wave_level,1'b0}+{2'b0,~wave_level};
assign audio={1'b0,audio_in[15:1]}+{1'b0,level3,5'd0};"""))


def mirror(dst):
    edit(dst/'nes_chr_snapshot.sv',
     (' reg [7:0] dirty;',""" reg [7:0] dirty;
 // One pending 128-byte region in addition to the original page mask.
 // Never replace an outstanding region. Other regions go to the page
 // mask, even while held. Pop at launch so a late write queues a retry.
 reg [5:0] region;
 reg pending_region,brief;
 wire enqueue=changed && (!pending_region || region==changed_group);
 always @(posedge clk)begin
   if(reset)pending_region<=0;
   else if(enqueue)begin region<=changed_group;pending_region<=1;end
   else if(state==SEEK && !(|dirty))pending_region<=0;
 end"""),
     ('changed && changed_page==p','changed && !enqueue && changed_page==p'),
     ('state==CLEAN && !dirty','state==CLEAN && !pending_region && !dirty'),
     ('if(!(|dirty) && !changed)state<=CLEAN;',"""brief<=!(|dirty);
     if(!(|dirty))begin
       if(pending_region)begin scan_addr<={region,7'd0};state<=FETCH;end
       else if(!changed)state<=CLEAN;
     end"""),
     ("scan_addr<=scan_addr+1'b1;\r\n     state<=(&scan_addr[9:0])?SEEK:FETCH;", """scan_addr<=scan_addr+1'b1;
     if(brief && (&scan_addr[6:0]))scan_addr[9:0]<=0;
     state<=((&scan_addr[6:0]) && (brief || &scan_addr[9:7]))?SEEK:FETCH;"""),
     ('!held && (dirty||changed)','!held && (dirty||pending_region||changed)'))


def prepare():
    for tree,src in SOURCES.items():
        dst=OUT/tree/tree
        shutil.copytree(src,dst,dirs_exist_ok=True)
        (audio if tree=='n19r' else mirror)(dst)
    for mode in MODES:
        link=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        src=link/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1441','1442',n))
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    prepare()
