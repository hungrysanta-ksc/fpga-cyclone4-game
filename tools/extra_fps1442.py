# SPDX-License-Identifier: MIT
"""Build candidates separately from the firmware allow-list."""
from pathlib import Path
import shutil
from prepare_fps1442 import audio, edit, OUT

def prepare(k):
    dst=OUT/(k+'-audio' if k!='n163' else k)/k
    source={'n163':'nes-cart1101/fit02','f7u':'nes-window1333/trial02','m5u':'nes-window1435/direct03'}[k]
    src=OUT.parent/source
    shutil.copytree(src/('fit/inputs' if k!='n163' else 'inputs'),dst)
    if k=='n163':
        audio(dst)
        return
    edit(dst/'nes_probe.sv',(".ext_audio('0)",".ext_audio(1'b1)"))
    if k=='m5u':
        f=dst/'cart_nrom.sv'
        edit(f,('assign audio=audio_in;', ''),('.mapper_data(prg_dout)', '.mapper_data(cart_out)'),
             ('wire [7:0] mapper_byte;', '''wire [7:0] mapper_byte,cart_out,music_out;
wire music_selected;
assign prg_dout=music_selected ? music_out : cart_out;'''),
             ('assign prg_bus_write=prg_ain', 'assign prg_bus_write=music_selected || prg_ain'),
             ('assign irq=0;', '''mmc5_audio1442 music(.clk(clk),.ce(ce && !paused),.reset(reset),
 .wr(prg_write),.rd(prg_read),.addr(prg_ain),.value(prg_din),.data_read(prg_from_ram),
 .inverted(audio_in),.mixed(audio),.irq(irq),.selected(music_selected),.q(music_out));'''))
        with f.open('ab') as fp:
            fp.write(b'\n'+Path(__file__).with_name('mmc5_audio1442.sv').read_bytes())
    else:
        f=dst/'cart_nrom.sv'
        edit(f,('assign audio=audio_in;',"""sunsoft5b1442 psg(.clk(clk),.reset(reset),.ce(ce && !paused),.wr(prg_write),
 .addr(prg_ain),.value(prg_din),.inverted(audio_in),.mixed(audio));"""))
        with f.open('ab') as fp:
            fp.write(b'\n'+Path(__file__).with_name('sunsoft5b1442.sv').read_bytes())

if __name__=='__main__':
    import sys
    prepare(sys.argv[1])
