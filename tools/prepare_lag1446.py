# SPDX-License-Identifier: MIT
"""LAG: latch the real core halt, finish a sample and apply post-DC gain."""
from prepare_boards1311 import PROBES
import shutil

OUT = PROBES / 'nes-window1446/lag'
BASE = PROBES / 'nes-window1445/lag/fit7/inputs'

def change(p, *pairs):
    b=p.read_bytes()
    for old,new in pairs:
        assert b.count(old.encode())==1,(p,old)
        b=b.replace(old.encode(),new.encode())
    p.write_bytes(b)

def prepare():
    target=OUT/'lag'
    shutil.copytree(BASE,target,dirs_exist_ok=True)
    # This VRC7 has its own scheduler independent of cart_ce. The one-dot
    # dejitter pulse is not a menu pause and must not silence a voice.
    change(target/'rtl/nes.v',
           ('.paused            (freeze_clocks),','.paused            (corepause_active),'))
    change(target/'cart_nrom.sv',
        ('lag_fm1445 synth(clk,reset,mute,ce','lag_fm1445 synth(clk,reset,mute,paused,ce'),
        ('module lag_fm1445(input clk,reset,mute,wr,','module lag_fm1445(input clk,reset,mute,paused,wr,'),
        ('count<=0;end\r\n else begin','''count<=0;end
 // Finish the current 12-operator sample before freezing at tick zero.
 // Nothing writes operator memory at zero. Save/restore takes precedence.
 else if(!paused || |tick)begin'''),
        ('level<=carrier ? voice[3:0] : patch_byte[5:2];',
         """level<=carrier ? ((&voice[3:0]) ? 4'd15 : {1'b0,voice[3:1]}) : patch_byte[5:2];"""),
        ("assign mixed={1'b0,inverted[15:1]}+{1'b0,mute?", """// Keep the APU at the original standalone level after the DAC's x4 gain.
 // Retain the original modulation depth and silent volume code.
assign mixed={2'b00,inverted[15:2]}+{1'b0,(mute || paused)?"""))
    change(target/'nes_dac162.sv',
        ('held_sample<=filtered;',"""// The previous mixer halved the APU and the DAC halved it again.
     // Boost after DC removal. Saturate both polarities before CDC.
     held_sample<=(&filtered[15:13] || !(|filtered[15:13])) ?
       {filtered[13:0],2'b00} : {filtered[15],{15{!filtered[15]}}};"""))
    reorder(target)
    return target

def reorder(target):
    a="wire [7:0] output_wave=(half_wave && wave[7]) ? 8'd0 : wave;"
    b="reg [7:0] wave;"
    change(target/'cart_nrom.sv',(a,'@@@'),(b,a),('@@@',b))

if __name__=='__main__':prepare()
