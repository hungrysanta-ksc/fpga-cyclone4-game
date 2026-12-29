# SPDX-License-Identifier: MIT
"""Dedicated FME-7 + Sunsoft 5B subset, PRG 256 KiB CHR 128 KiB."""
from pathlib import Path
from prepare_boards1311 import PROBES,edit,shutil
OUT=PROBES/'nes-window1445/gim'
def build():
    tree=OUT/'gim'
    shutil.copytree(PROBES/'nes-window1333/trial02/fit/inputs',tree,dirs_exist_ok=True)
    # Remove just the synchronizer constraint whose source is now tied low.
    sdc=tree/'board.sdc'
    sdc.write_bytes(b''.join(l for l in sdc.read_bytes().splitlines(True) if b'|fm_small}' not in l))
    edit(tree/'nes_probe.sv',(".ext_audio('0)",".ext_audio(1'b1)"),
         ("21'h01ffff","21'h03ffff"),("{2'b00,!fm_small,17'h1ffff}","20'h1ffff"))
    edit(tree/'nes_rom_spi.sv',("fm_bound ? (fm_small ? 8'ha6 : 8'h93) : 8'hc8","8'hc5"),
        ("fm_small<=pending_arg[2]","fm_small<=0"),("(arg & 8'hfa)!=8'h42","(arg & 8'hfe)!=8'h02"))
    edit(tree/'nes_rom_loader.sv',("{4'h8,loaded_bytes[18],loaded_bytes[16:0]}","{5'h10,loaded_bytes[16:0]}"),
         ("(|loaded_bytes[19:17])","loaded_bytes[18]",4),
         ("(fm_small ? 20'h40000 : 20'h60000)","20'h60000"),("{!fm_small,fm_small}","2'b10"))
    edit(tree/'nes_source_epoch207.sv',("(fm_small ? 20'h40000 : 20'h60000)","20'h60000"))
    f=tree/'nes_rom_service.sv'
    edit(f,("25'h20000","25'h40000"),("(fm_small ? 22'h220000 : 22'h240000)","22'h220000",2),
          ('cpu_line_valid[cpumem_addr[2:0]] && cpu_line_tag[cpumem_addr[2:0]]==cpumem_addr[18:3]','cpu_cached && cpu_tag==cpumem_addr[18:0]'),
          ('cpu_line_byte[cpumem_addr[2:0]]','cpu_byte'))
    f.write_text('\n'.join(l for l in f.read_text().split('\n') if 'cpu_line_' not in l and '//141 Eight direct-' not in l))
    edit(tree/'nes_rom_boot.sv',("(|check_address[19:17])","check_address[18]"),
         ("(fm_small || check_address[17])","check_address[17]"),
         ("{4'h8,check_address[18],check_address[16:0]}","{5'h10,check_address[16:0]}"),
         ("raw_check_address[21] && raw_check_address[17],raw_check_address[21] && !raw_check_address[17]","raw_check_address[21],raw_check_address[17]"))
    edit(tree/'rtl/savestates.vhd',('word_index<=35','word_index<=39'))
    f=tree/'cart_nrom.sv'
    edit(f,('128 KiB PRG ROM, 128/256 KiB CHR ROM','256 KiB PRG ROM, 128 KiB CHR ROM'),
         ('reg [11:0] banks;', 'reg [14:0] banks;'),("19'd0,pending","16'd0,pending"),("SaveStateBus_Din[44:0]","SaveStateBus_Din[47:0]"),
         ('[3:0] page=lo ? low[3:0]', '[4:0] page=lo ? low[4:0]'),("4'hf;","5'h1f;"),("8'd0,page","7'd0,page"),
         ("banks[3:0]","banks[4:0]",2),("banks[7:4]","banks[9:5]",2),("banks[11:8]","banks[14:10]",2),
         ("<=prg_din[3:0];","<=prg_din[4:0];",4),('command<=prg_din[4:0]','command<=prg_din[3:0]'),
         ('wire [63:0] word_out=',"wire [63:0] psg_out;\nwire [63:0] word_out=SaveStateBus_Adr[9:2]==9 && SaveStateBus_Adr[1:0]!=3 ? psg_out : "),
         ('assign audio=audio_in;',"""gim1445_tones psg(.clk(clk),.reset(reset),.ce(ce && !paused && !SaveStateBus_load),.wr(prg_write),
 .addr(prg_ain),.value(prg_din),.inverted(audio_in),.mixed(audio),
 .ss_addr(SaveStateBus_Adr),.ss_we(SaveStateBus_wren && !SaveStateBus_rst && SaveStateBus_load),
 .ss_data(SaveStateBus_Din),.ss_q(psg_out));"""))
    with f.open('ab') as h:
        h.write(b'\n'+Path(__file__).with_name('tones_gim1445.sv').read_bytes().rstrip(b'\r\n')+b'\r\n')
if __name__=='__main__':build()
