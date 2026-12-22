# SPDX-License-Identifier: MIT
"""Share MMC3 and TxSROM with identical physical ROM geometry."""
import shutil
import sys
from prepare_boards1311 import edit,bind_geometry,PROBES
from prepare_boards1317 import OUT as PRIOR

OUT=PROBES/'nes-window1319'
BASE=PROBES/'nes-cart1106/fit-m4lc/inputs'
TREE='m4t'


def board(dst,tree=TREE):
    b=dst/tree
    shutil.copytree(BASE,b)
    # Here BEGIN bit 2 selects wiring only. Both ROM masks stay constant.
    bind_geometry(b,'mt','bd','98','9e',selector_only=True)
    edit(b/'nes_probe.sv', ('module nes_probe(', 'module nes_probe(input wire mt_small,'),
         (".mapper_flags(64'd4)", ".mapper_flags(mt_small ? 64'd118 : 64'd4)"))
    edit(b/'cart_nrom.sv', (".flags(32'd4)", ".flags(flags[31:0])"))
    # Keep the 168 MHz counter enable local. Trial 01 missed phase[8]
    # to loaded_bytes[17:19] by 0.239 ns. Tighten setup, retain hold.
    with (b/'board.sdc').open('a') as fp:
        fp.write("""
set mt_count [get_registers {*|nes_rom_loader:loader|loaded_bytes*}]
set mt_phase [get_registers {*|nes_rom_loader:loader|phase*}]
if {[get_collection_size $mt_count] != 20 || [get_collection_size $mt_phase] < 8} {error "loader registers [get_collection_size $mt_count] [get_collection_size $mt_phase]"}
set_max_delay 4.900 -from $mt_phase -to $mt_count
# Trial 03 had two late consumers of the synchronized diagnostic reset.
set mt_release [cdc181_exact {nes_live_joint:core|nes_domain_reset124:diagnostic_release|release_reset[1]}]
foreach mt_dest {
    nes_sink_bridge165:sink|nes_sink_bus165:bus|map_progress
    nes_screen_status151:screen_status|nes_menu_reply:menu|cancelled
    nes_screen_status151:screen_status|nes_display1010:trace|clear
    nes_sink_bridge165:sink|nes_sink_spi165:endpoint|progress
    nes_sink_bridge165:sink|nes_sink_spi165:endpoint|stop_at_command
} {
    set_max_delay 5.350 -from $mt_release -to [cdc181_exact $mt_dest]
}
""")


def arm(dst,mode):
    link=dst/mode/'link'
    shutil.copytree(PRIOR/'trial01'/mode/'link',link)
    s=link/'src'
    edit(s/'nes_menu_diagnostic.c',(r'"m4lc\0"',r'"m4t\0"'),(r'"txs\0"',r'"m4t\0"'))
    edit(s/'nes_mmc479.h',('#define NES_BEGIN_SIZE (',"""#define NES_MT(id) ((id)==0x9e || ((id)==0x98 && !nes_nr_vertical))
#define NES_BEGIN_SIZE (NES_MT(nes_board_id) ? (nes_board_id==0x9e ? 68u : 64u) : """))
    edit(s/'nes_run136.inc',('0xbc:nes_board_id','0xbc:NES_MT(nes_board_id)?0xbd:nes_board_id'))
    if mode=='debug':
        count=0
        for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
            orig=data=f.read_bytes()
            for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                count+=data.count(prefix+b'1317')
                data=data.replace(prefix+b'1317',prefix+b'1319')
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
