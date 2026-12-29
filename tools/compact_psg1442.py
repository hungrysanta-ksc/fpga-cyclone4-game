# SPDX-License-Identifier: MIT
"""Feasibility build only for 256K+128K mapper 69. No retail boot ID."""
from pathlib import Path
from prepare_fps1442 import OUT,edit,shutil
def build():
    tree=OUT/'tones/f7u'
    shutil.copytree(OUT.parent/'nes-window1333/trial02/fit/inputs',tree)
    edit(tree/'nes_probe.sv',(".ext_audio('0)",".ext_audio(1'b1)"),
         ("21'h01ffff","21'h03ffff"),("{2'b00,!fm_small,17'h1ffff}","20'h1ffff"))
    edit(tree/'nes_rom_loader.sv',("(|loaded_bytes[19:17])?{4'h8,loaded_bytes[18],loaded_bytes[16:0]}","loaded_bytes[18]?{5'h10,loaded_bytes[16:0]}"))
    edit(tree/'nes_rom_service.sv',("25'h20000","(fm_small ? 25'h20000 : 25'h40000)"),("(fm_small ? 22'h220000 : 22'h240000)","22'h220000",2))
    edit(tree/'nes_rom_boot.sv',("(|check_address[19:17])","check_address[18]"),("{4'h8,check_address[18],check_address[16:0]}","{5'h10,check_address[16:0]}"),("raw_check_address[21] && raw_check_address[17],raw_check_address[21] && !raw_check_address[17]","raw_check_address[21],raw_check_address[17]"))
    f=tree/'cart_nrom.sv'
    edit(f,('reg [11:0] banks;', 'reg [14:0] banks;'),("19'd0,pending","16'd0,pending"),("SaveStateBus_Din[44:0]","SaveStateBus_Din[47:0]"),
         ('[3:0] page=lo ? low[3:0]', '[4:0] page=lo ? low[4:0]'),("4'hf;","5'h1f;"),("8'd0,page","7'd0,page"),
         ("banks[3:0]","banks[4:0]",2),("banks[7:4]","banks[9:5]",2),("banks[11:8]","banks[14:10]",2),
         ("<=prg_din[3:0];","<=prg_din[4:0];",4),('command<=prg_din[4:0]','command<=prg_din[3:0]'),
         ('assign audio=audio_in;',"""psg_tones1442 psg(.clk(clk),.reset(reset),.ce(ce && !paused),.wr(prg_write),
 .addr(prg_ain),.value(prg_din),.inverted(audio_in),.mixed(audio));"""))
    with f.open('ab') as h:
        h.write(b'\n'+Path(__file__).with_name('psg_tones1442.sv').read_bytes())
if __name__=='__main__':build()
