# SPDX-License-Identifier: MIT
"""Select horizontal MMC3 PRG size separately from TxSROM wiring."""
import shutil
import sys
from prepare_boards1311 import PROBES,edit,bind_nes_domain
from prepare_boards1312 import prg_geometry
from prepare_boards1319 import OUT as PRIOR,board as horizontal

OUT=PROBES/'nes-window1320'
TREE='m4h'
BASE=PRIOR/'trial04/m4t'


def board(dst):
    horizontal(dst,TREE)
    b=dst/TREE
    assert all((BASE/p.relative_to(b)).read_bytes()==p.read_bytes() for p in b.rglob('*') if p.is_file())
    # BEGIN[3] chooses 128 KiB, [2] selects TxSROM. Reject both together.
    edit(b/'nes_rom_spi.sv',
         ('output reg mt_small,','output reg m4_small,mt_small,'),
         ("(mt_small ? 8'h9e : 8'h98) : 8'hbd", "(m4_small ? 8'h97 : mt_small ? 8'h9e : 8'h98) : 8'hbe"),
         ("(arg & 8'hfa)!=8'h42","(arg & 8'hf2)!=8'h42 || &arg[3:2]"),
         ('mt_small<=0;', 'm4_small<=0;mt_small<=0;'),
         ('mt_small<=pending_arg[2];','{m4_small,mt_small}<=pending_arg[3:2];'))
    edit(b/'nes_spi_boot.sv',('output wire mt_small,','output wire m4_small,mt_small,'),
         ('control(.mt_small','control(.m4_small(m4_small),.mt_small'),
         ('boot(.check_enable','boot(.m4_small(m4_small),.check_enable'),
         ('content_lifetime(.mem_clk','content_lifetime(.m4_small(m4_small),.mem_clk'))
    def patch(path,*changes):
        edit(path,*[tuple(x.replace('@family@','m4') for x in pair) for pair in changes])
    edit(b/'nes_live_joint.sv',('loader_boot(.mt_small(mt_mem),.source_local_reset207',
         'loader_boot(.source_local_reset207'))
    bind_nes_domain(b,'m4',patch)
    edit(b/'nes_live_joint.sv',('loader_boot(.m4_small','loader_boot(.mt_small(mt_mem),.m4_small'),
         ('native_frame(', 'native_frame(.m4_small(m4_small),'))
    edit(b/'nes_rom_loader.sv',("22'h200000+{4'd0,loaded_bytes[17:0]}","{4'h8,loaded_bytes[17:0]}"))
    prg_geometry(b)
    # Each supported payload ends on a 128 KiB boundary. Compare the
    # segment and within-segment address without a mode-dependent subtract.
    edit(b/'nes_rom_loader.sv',
         ('loaded_bytes<total;', 'loaded_bytes[19:17]<total[19:17];'),
         ("loaded_bytes==total-1'b1;",
          "(&loaded_bytes[16:0]) && (loaded_bytes[19:17]=={2'b01,!m4_small});"))
    # m4sc waits at any CHR read, including background fetches. The other
    # two geometries wait only on the even sprite-preview edge. Preserve
    # the bounded wait counter and the independent sample check.
    edit(b/'rtl/nes.v',('sprite_preview699 && !cycle[0];',
                         '(!prg_mask[17] || (sprite_preview699 && !cycle[0]));'))
    # Preserve the small board's first-band split rule only for this mode.
    edit(b/'nes_native_capture201.sv',('module nes_native_capture201(', 'module nes_native_capture201(input wire m4_small,'))
    edit(b/'nes_native_frame201.sv',('#(parameter TILE_QUERY=1)(', '#(parameter TILE_QUERY=1)(input wire m4_small,'),
         ('compact(', 'compact(.m4_small(m4_small),'))
    edit(b/'nes_native_compact181.sv',
         ('module nes_native_compact181(', 'module nes_native_compact181(input wire m4_small,'),
         ('assign row_needs_patch=row_bad || (column!=33 && !empty_row);',
          '''wire split_first_band=m4_small && row_count<8 && previous_valid && different && row_fine!=0;
 assign row_needs_patch=row_bad || (column!=33 && !empty_row) || split_first_band;'''))


def arm(dst,mode):
    link=dst/mode/'link'
    shutil.copytree(PRIOR/'trial01'/mode/'link',link)
    s=link/'src'
    edit(s/'nes_menu_diagnostic.c',(r'"m4sc\0"',r'"m4h\0"'),(r'"m4t\0"',r'"m4h\0"',2))
    edit(s/'nes_mmc479.h',
         ('((id)==0x98 && !nes_nr_vertical)','((unsigned)((id)-0x97)<2u && !nes_nr_vertical)'),
         ('nes_board_id==0x9e ? 68u : 64u','nes_board_id==0x97 ? 72u : nes_board_id==0x9e ? 68u : 64u'))
    edit(s/'nes_run136.inc',('0xbd:nes_board_id','0xbe:nes_board_id'))
    if mode=='debug':
        count=0
        for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
            orig=data=f.read_bytes()
            for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                count+=data.count(prefix+b'1319')
                data=data.replace(prefix+b'1319',prefix+b'1320')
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
