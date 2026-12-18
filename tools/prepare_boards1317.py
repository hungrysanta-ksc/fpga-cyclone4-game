# SPDX-License-Identifier: MIT
"""Share mapper 195 on the memory side, after mixed RAM/ROM decoding."""
import shutil
import sys
from prepare_boards1311 import edit,bind_geometry,PROBES
from test_boards1316 import OUT as PRIOR

OUT=PROBES/'nes-window1317'
BASE=PROBES/'nes-cart1117/fit-e-mx195/inputs'
TREE='mx195u'


def board(dst):
    b=dst/TREE
    shutil.copytree(BASE,b)
    bind_geometry(b,'mx','bc','9f','a0',memory_only=True)
    size="(mx_small ? 20'ha0000 : 20'hc0000)"
    edit(b/'nes_rom_spi.sv',("20'hc0000",size,2))
    edit(b/'nes_source_epoch207.sv',
         ('module nes_source_epoch207(', 'module nes_source_epoch207(input wire mx_small,'),
         ("20'hc0000",size))
    edit(b/'nes_rom_loader.sv',
         ('input wire load_begin,','input wire mx_small,load_begin,'),
         ("20'hc0000",size),("12'hbff","(mx_small ? 12'h9ff : 12'hbff)"))
    edit(b/'nes_rom_boot.sv',
         ('module nes_rom_boot(', 'module nes_rom_boot(input wire mx_small,'),
         ('loader(.check_loaded','loader(.mx_small(mx_small),.check_loaded'),
         ('reader(.clk(clk)', 'reader(.mx_small(mx_small),.clk(clk)'),
         ("20'hc0000",size))
    # Logical CHR banks 128..131 stay ROM, even when mirrored onto 0..3.
    # Fold byte A17 at the physical address register, not at the pins.
    # The response tag remains logical. Valid check reads are in range.
    edit(b/'nes_rom_physical.sv',
         ('input wire check_mode,check_request,','input wire mx_small,check_mode,check_request,'),
         ('selected_address[21:2]', 'selected_address[21:18],selected_address[17] & ~(mx_small & selected_address[21]),selected_address[16:2]'))
    # One additional fanout of the same immutable address bundle. Source
    # stays locked through the synchronized return ACK. The destination
    # can only take it after both toggle synchronizer stages.
    path=b/'cdc576.sdc'
    edges=[s for s in path.read_text().splitlines() if '|address_hold[21]}' in s]
    assert len(edges)==2 and edges[0].startswith('set_max_delay 11.904 ') and edges[1].startswith('set_false_path -hold ')
    for edge in edges:
        assert edge.count('|check_response_address[21]')==1
        edit(path,(edge,edge+'\n'+edge.replace('|check_response_address[21]','|check_response_address[17]')))
    # Tighten placement for the 168 MHz epoch counter including saturation.
    with (b/'board.sdc').open('ab') as fp:
        fp.write(b'\nset mx_epoch [get_registers {*|content_lifetime|serial*}]\n'
                 b'if {[get_collection_size $mx_epoch] != 32} {error "epoch register count"}\n'
                 b'set_max_delay 4.9 -from $mx_epoch -to $mx_epoch\n')


def arm(dst,mode):
    link=dst/mode/'link'
    shutil.copytree(PRIOR/'trial01'/mode/'link',link)
    s=link/'src'
    edit(s/'nes_menu_diagnostic.c',(r'"mx195\0" "mx195s\0"',r'"mx195u\0" "mx195u\0"'))
    edit(s/'nes_mmc479.h',('#define NES_BEGIN_SIZE (',"""#define NES_MX195(id) ((unsigned)((id)-0x9f)<2u)
#define NES_BEGIN_SIZE (NES_MX195(nes_board_id) ? (nes_board_id==0xa0 ? 68u : 64u) : """))
    edit(s/'nes_run136.inc',('0xbb:nes_board_id','0xbb:NES_MX195(nes_board_id)?0xbc:nes_board_id'))
    if mode=='debug':
        count=0
        for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
            orig=data=f.read_bytes()
            for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                count+=data.count(prefix+b'1316')
                data=data.replace(prefix+b'1316',prefix+b'1317')
            if orig!=data:f.write_bytes(data)
        assert count==7
    for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    dest=OUT/sys.argv[1]
    for step in sys.argv[2:] or ['board','arm']:
        if step=='board':board(dest)
        elif step=='arm':
            for mode in ('debug','release'):arm(dest,mode)
        else:raise ValueError(step)
