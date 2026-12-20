# SPDX-License-Identifier: MIT
"""MMC1 CHR RAM, SXROM with 8 or 16 KiB CHR RAM and 32 KiB WRAM."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1336'
PRIOR=PROBES/'nes-window1335'
BASE=PRIOR/'arm01'
SMALL=PROBES/'nes-cart1092/route-sx/inputs'
LARGE=PROBES/'nes-cart1092/shared-sx16/inputs'
TREE='sxu'
NAME='nes-sxu.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    assert (SMALL/'sink-program.hex').read_bytes()==(b/'sink-program.hex').read_bytes()
    bind_geometry(b,'sx','cb','80','86',selector_only=True)
    # Keep the split-write and blank-row capture used by Tenchi. The wide
    # board still owns the SRAM mirror, READ16 stalls and state machine.
    for unit in ('rtl/ppu.sv','nes_native_capture201.sv','nes_native_frame201.sv',
                 'nes_native_planes165.sv','nes_native_compact181.sv','nes_native_raster181.sv'):
        shutil.copyfile(SMALL/unit,b/unit)
    for unit in ('nes_probe.sv','rtl/nes.v'):
        edit(b/unit,('output wire native_scroll_access,','output wire native_scroll_access, native_addr_write,'),
             ('.native_scroll_access(native_scroll_access),',
              '.native_addr_write(native_addr_write),.native_scroll_access(native_scroll_access),'))
    edit(b/'nes_live_joint.sv',('nes_probe dut(.*);','wire native_addr_write;\n nes_probe dut(.*);'),
         ('.ppu_read(ppumem_read),.ppu_valid(rom_ppu_valid),',
          '.address_change(native_addr_write),.pattern_data(ppumem_din),.ppu_read(ppumem_read),.ppu_valid(rom_ppu_valid),'))
    # The 1092 16 KiB implementation still compared WIDTH to 13 and
    # cleared only the first 2 KiB on warm reset. Scrub every CHR byte.
    edit(b/'nes_checkpoint_memory.sv',('WIDTH==13 || scrub<2048','i==CHR || scrub<2048'))
    # The same CHR mask reaches the mapper, the lookahead and the state
    # engine. Keep all five CHR register bits for the outer PRG/WRAM pins.
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire sx_small,'),
         ("20'h03fff","{6'd0,!sx_small,13'h1fff}"))
    edit(b/'cart_nrom.sv',("22'h200000 | chr)", "22'h200000 | (chr & chr_mask[13:0]))"),
         ("22'h200000 | prediction;", "22'h200000 | (prediction & chr_mask[13:0]);"))
    edit(b/'rtl/nes.v',('savestates savestates (','savestates savestates (.sx_small(!chr_mask[13]),'))
    edit(b/'nes_live_joint.sv',('state_port(.boot_hold','state_port(.sx_small(sx_small),.boot_hold'))
    edit(b/'nes_checkpoint_spi.sv',('input wire clk,reset,ss','input wire sx_small,clk,reset,ss'),
         ('stream_addr>=BASE+2*WORDS','stream_addr>=BASE+2*WORDS || (sx_small && stream_addr>=BASE+2*5730)'))
    # File offsets after CHR differ by 1024 words. The CIRAM and CPU
    # addresses already use the common low 8 bits of aligned_word.
    edit(b/'rtl/savestates.vhd',
         ('      reset_in                : in', '      sx_small : in std_logic;\n      reset_in                : in'),
         ('-- Only the architecture is substituted; the upstream entity is retained.',
          '-- The bound mode is stable across the complete save/load transaction.'),
         ('   constant last_word : bases := (96,97,2145,2401,2657,6753);',
          '   signal last_word : bases;\n   signal work_base : unsigned(12 downto 0);'),
         ('   constant size_header : std_logic_vector(63 downto 0) := x"000034C400000000";',
          '   signal size_header : std_logic_vector(63 downto 0);'),
         ('   -- All region bases', '''   last_word <= (96,97,1121,1377,1633,5729) when sx_small='1' else (96,97,2145,2401,2657,6753);
   size_header <= x"00002CC400000000" when sx_small='1' else x"000034C400000000";
   work_base <= to_unsigned(1634,13) when sx_small='1' else to_unsigned(2658,13);
   -- All region bases'''),
         ('word_index-to_unsigned(2658,13)','word_index-work_base'))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"sx16\0"',r'"sxu\0"'),(r'"sx\0"',r'"sxu\0"'))
        edit(s/'nes_run136.inc',('unsigned initial=', 'unsigned initial=(nes_board_id==0x80 || nes_board_id==0x86) ? 0xcb : '))
        edit(s/'nes_mmc479.h',('nes_board_id==0xa6||','nes_board_id==0x86||nes_board_id==0xa6||'),
             ('nes_board_id==0x93||','nes_board_id==0x80||nes_board_id==0x93||'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1335')
                    data=data.replace(prefix+b'1335',prefix+b'1336')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    {'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
