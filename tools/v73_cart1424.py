# SPDX-License-Identifier: MIT
"""Fixed VRC3 image using AXD's CHR RAM, WRAM, snapshot and save paths."""
from pathlib import Path
import shutil
import sys

PROBES = Path(__file__).resolve().parents[2] / 'probes'
OUT = PROBES / 'nes-window1424'
AXD = PROBES / 'nes-window1418/sync/axd'
TRIAL = 'cv01'


def edit(path, *changes):
    s = path.read_text()
    for old, new in changes:
        assert s.count(old) == 1, (path,old)
        s = s.replace(old, new)
    path.write_bytes(s.encode())


def prepare(dst):
    shutil.copytree(AXD, dst)
    edit(dst/'board.qsf', ('NUM_PARALLEL_PROCESSORS 4', 'NUM_PARALLEL_PROCESSORS 2'))
    cart = dst/'cart_nrom.sv'
    text = cart.read_text()
    body = Path(__file__).with_suffix('.sv').read_text()
    edit(cart, ('Local-only UxROM integration', 'Local-only VRC3 integration'),
         (text[text.index('// BEGIN latches'):text.index('assign prg_allow=')], body+'\n'),
         ('assign vram_a10=ax ? page[4] : (fixed_profile || flags[16]) ? chr_ain_orig[10] : chr_ain_orig[11];', ''),
         ('assign {irq,prg_bus_write', 'assign {prg_bus_write'))
    # No board selector or geometry crossing on this fixed board. Remove
    # exactly the five former configuration register paths and their holds.
    path = dst/'nes_live_joint.sv'
    s = path.read_text()
    edit(path, (s[s.index(' wire [3:0] ux_config_raw;'):s.index(' nes_probe dut(.*);')], ''),
         ('.ux_config(ux_config_raw),.ax_small(ax_mem),', ''),
         ('.ax_small(ax_small && |ux_config[3:2]),', ''))
    path = dst/'board.sdc'
    removed = [line for line in path.read_text().splitlines() if '|ux_meta[' in line or '|ax_meta}' in line]
    assert len(removed)==10 and all('|ux_config[' in line or '|ax_small}' in line for line in removed)
    edit(path, *((line+'\n', '') for line in removed))
    edit(dst/'nes_probe.sv', ('input wire ax_small,input wire [3:0] ux_config,', ''),
         (".mapper_flags({43'd0,ax_small,ux_config,((ax_small && (ux_config[3] || ux_config[0])) ? 16'h8007 : 16'h8002)}),",
          ".mapper_flags(64'h8049),"),
         (".prg_mask({2'b00,ax_small && |ux_config[3:2],18'h3ffff}),", ".prg_mask(21'h1ffff),"))
    edit(dst/'nes_rom_service.sv', ('input wire ax_small,', ''),
         ('!(|cpumem_addr[24:19]) && (ax_small || !cpumem_addr[18])', '!(|cpumem_addr[24:17])'))
    edit(dst/'nes_spi_boot.sv', ('output wire ax_small,', ''), ('output wire [3:0] ux_config,', ''),
         ('.ux_config(ux_config),.ax_small(ax_small),', ''),
         ("ux_total=ax_small ? (|ux_config[3:2] ? 20'h80000 : 20'h40000) : (20'h08000 << ux_config[3:2]);",
          "ux_total=20'h20000;"))
    edit(dst/'nes_rom_spi.sv', ('output reg [3:0] ux_config,output reg ax_small,', 'output reg '),
         ("""wire [7:0] ax_id=ax_bound ? (!ax_small ? 8'ha4 : ux_config[3] ? 8'h82 :
   ux_config[2] ? 8'had : ux_config[0] ? 8'hb0 : 8'h9d) : 8'hd2;""", "wire [7:0] ax_id=8'hc4;"),
         ("""if(reset)begin ax_small<=0;ax_bound<=0;end
   else begin
     if(captured && pending_command==0 && !ax_bound)ax_small<=|pending_arg[7:6];
     if(load_begin)ax_bound<=1;
   end""", "if(reset)ax_bound<=0;else if(load_begin)ax_bound<=1;"),
         ("""!((arg & 8'hc2)==8'h02 || (arg & 8'hf2)==8'h42 ||
               arg[7:1]==7'h29 || arg[7:1]==7'h41)""", "arg[7:1]!=7'd1"),
         ('load_chr32<=0;ux_config<=0;', 'load_chr32<=0;'),
         ('if(!ax_bound)ux_config<={pending_arg[7] || ~|pending_arg[6:5],pending_arg[4:2]};', ''))


if __name__ == '__main__':
    prepare(OUT/sys.argv[1]/'v73')
