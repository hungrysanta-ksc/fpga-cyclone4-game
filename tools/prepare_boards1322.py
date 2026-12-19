# SPDX-License-Identifier: MIT
"""One MMC3/TxSROM image. Bind initial mirroring before leaving reset."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit

OUT=PROBES/'nes-window1322'
PRIOR=PROBES/'nes-window1321'
H=PRIOR/'trial06/m4h'
V=PROBES/'nes-window1316/trial02/m4v'
TREE='m4u'
NAME='nes-m4u.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(H,b)
    # Count only complete 128 KiB regions. There are three or four,
    # so all twenty address bits are checked by the high three bits.
    edit(b/'nes_rom_boot.sv',
         ("check_address < (m4_small ? 20'h60000 : 20'h80000)",
          "!check_address[19] && !(m4_small && &check_address[18:17])"))
    # Carry the original OAM owner through the same 64-bit fragment format.
    for n in ('nes_native_capture201.sv','nes_native_compact181.sv','nes_native_frame201.sv',
              'nes_native_planes165.sv','nes_native_raster181.sv','nes_rom_service.sv',
              'rtl/ppu.sv','rtl/nes.v'):
        shutil.copyfile(V/n,b/n)
    edit(b/'nes_rom_spi.sv',
         ('m4_small,mt_small,load_begin','m4_small,mt_small,vertical,load_begin'),
         ("8'h98) : 8'hbe","8'h98) : 8'hbf"),
         ('mt_small<=0;mt_bound','mt_small<=0;vertical<=0;mt_bound'),
         ('{m4_small,mt_small}<=pending_arg[3:2]','{vertical,m4_small,mt_small}<=pending_arg[4:2]'),
         ("(arg & 8'hf2)!=8'h42 || &arg[3:2]","(arg & 8'he2)!=8'h42 || (arg[2] && |arg[4:3])"))
    edit(b/'nes_spi_boot.sv',('output wire m4_small,mt_small,','output wire m4_small,mt_small,vertical,'),
         ('control(.m4_small','control(.vertical(vertical),.m4_small'))
    attr=('output wire [7:0] native_obj_attribute,native_obj_x,',
          'output wire [10:0] native_obj_attribute,output wire [7:0] native_obj_x,')
    edit(b/'nes_live_joint.sv',attr,
         ('wire mt_mem;',"""wire vertical_mem;
 (* preserve *) reg vertical_meta,vertical;
 always @(posedge clk)begin vertical_meta<=vertical_mem;vertical<=vertical_meta;end
 wire mt_mem;"""),
         ('loader_boot(.mt_small','loader_boot(.vertical(vertical_mem),.mt_small'),
         ('native_frame(.m4_small','native_frame(.vertical(vertical),.m4_small'))
    sdc=b/'board.sdc'
    with sdc.open('ab') as fp:
        fp.write(b"""
# The ROM validation address qualifies the physical address enable.
# Budget below the 5.952 ns period. Do not relax hold or other paths.
set check_index [get_registers {*|nes_rom_spi_check:control|check_next*}]
set check_out [get_registers {*|nes_rom_physical:reader|check_response_address*}]
if {[get_collection_size $check_index] < 20 || [get_collection_size $check_out] < 17} {error "missing ROM readback registers"}
set_max_delay 5.200 -from $check_index -to $check_out
""")
        for line in (H/'board.sdc').read_bytes().splitlines():
            if b'control|mt_small' in line:
                fp.write(line.replace(b'mt_small',b'vertical').replace(b'mt_meta',b'vertical_meta')+b'\n')
    edit(b/'nes_probe.sv',attr,('input wire mt_small,','input wire mt_small,vertical,'),
         ("mt_small ? 64'd118 : 64'd4","mt_small ? 64'd118 : {49'd0,vertical,14'd4}"))
    edit(b/'rtl/nes.v',("div_ppu==3 && ppumem_read && ppumem_addr[21:18]==4'h8;",
                        """div_ppu==3 && ppumem_read && ppumem_addr[21:18]==4'h8 &&
   (mapper_flags[14] || !prg_mask[17] || (sprite_preview699 && !cycle[0]));"""),
         ('PPU ppu(', 'PPU ppu(.vertical(mapper_flags[14]),'))
    # Keep the horizontal board's defined power-up state. Rendering can
    # start before the game has written OAM, including before a first LOAD.
    edit(b/'rtl/ppu.sv',('.power_up_uninitialized("TRUE")','.power_up_uninitialized("FALSE")',6),
         ('module PPU(', 'module PPU(input wire vertical,'),
         ('assign native_fine_x=cycle==257','assign native_fine_x=!vertical ? fine_x_scroll : cycle==257'))
    for n in ('nes_native_capture201','nes_native_frame201'):
        a='module '+n+(' #(parameter TILE_QUERY=1)' if 'frame' in n else '')+'('
        edit(b/(n+'.sv'),(a,a+'input wire m4_small,vertical,'))
    edit(b/'nes_native_frame201.sv',
         ('wire empty_obj=','wire empty_obj=vertical && '),
         (' wire non_backdrop,blank_no_fetch;',''),
         (' nes_native_planes165 fetch(',''' wire non_backdrop,blank_no_fetch;
 wire sprite_lines=m4_small && !vertical;
 wire blank_verified=sprite_lines && blank_no_fetch;
 nes_native_planes165 fetch('''),
         ('.display_mask(display_mask),.row_commit(row_commit),.row_patched(row_patched),',
          '.display_mask(display_mask),.row_commit(row_commit),.row_patched(row_patched || blank_verified),'),
         ('raster_patch || compact_patch || fetch_patch','raster_patch || compact_patch || (fetch_patch && !blank_verified)'),
         ('compact(', 'compact(.small_bg(sprite_lines),.vertical(vertical),'),
         ('raster(.raw_full','raster(.small_bg(sprite_lines),.vertical(vertical),.raw_full'))
    edit(b/'nes_native_raster181.sv',
         ('input wire raw_full,empty_obj,','input wire small_bg,vertical,raw_full,empty_obj,'),
         ('assign blank_no_fetch=((line_mask & 8\'hf9)==0 && !row_bad && !non_backdrop);',
          """wire keep_obj=small_bg && line_mask[4] && !normal_mask[2];
 assign blank_no_fetch=!row_bad && (((line_mask & 8'hf9)==0 && !non_backdrop) || (small_bg && line_mask==8'h10));"""),
         ('(!line_mask[3] && non_backdrop)','(!line_mask[3] && !keep_obj && non_backdrop)'),
         ('line_mask[4] && line_mask[3],line_mask[3],','keep_obj || (line_mask[4] && line_mask[3]),line_mask[3],'),
         ('line_v<=scroll_v;line_t<=scroll_t;', 'line_v<=scroll_v;line_t<=scroll_t;if(!vertical)line_fine<=fine_x;'),
         ('if(midline && dot==257)','if(midline && vertical && dot==257)'),
         ('(dot!=257 && fine_x[0]', '(vertical && dot!=257 && fine_x[0]'),
         ('pattern_mode!=line_mode ||', '(!vertical && fine_x!=line_fine) || pattern_mode!=line_mode ||'))
    edit(b/'nes_native_compact181.sv',
         ('module nes_native_compact181(', 'module nes_native_compact181(input wire small_bg,vertical,'),
         ('blank_no_fetch && column==0;', 'blank_no_fetch && (small_bg || column==0);'),
         ('split_first_band=row_count<8','split_first_band=(small_bg || vertical) && row_count<8'),
         ('row_bad || (column!=33 && !empty_row) || split_first_band;',
          '(row_bad || column!=33 || split_first_band) && !(empty_row && (small_bg || !row_bad));'),
         ('reg [2:0] row_fine;', 'reg [2:0] row_fine,last_fine;'),
         ('wire changed=different || !previous_valid;',"""wire changed=different || !previous_valid ||
   (!vertical && (row_fine==0 || row_fine!=last_fine+3'd1));"""),
         ('previous_valid<=!row_patched && !empty_row;', 'previous_valid<=!row_patched && !empty_row;last_fine<=row_fine;'))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(PRIOR/'trial01'/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"m4h\0"',r'"m4u\0"',3),
             ('    if(NES_M4_VERTICAL(id))board="m4v";',''))
        edit(s/'nes_mmc479.h',
             ('// 0x97 and 0x98 also select the unmodified horizontal images.',
              '// BEGIN bit 4 is the initial mirroring. TxSROM uses bit 2 instead.'),
             ('((unsigned)((id)-0x97)<2u && !nes_nr_vertical)','(unsigned)((id)-0x97)<2u'),
             ('(nes_board_id==0x97 ? 72u : nes_board_id==0x9e ? 68u : 64u)',
              '(nes_board_id==0x9e ? 68u : 64u | (nes_board_id==0x97 ? 8u : 0u) | (nes_nr_vertical ? 16u : 0u))'),
             ('NES_M4_VERTICAL(nes_board_id) ? (nes_board_id==0x97 ? 68u : 64u) : ',''),
             ('#define NES_M4_VERTICAL(id) ((unsigned)((id)-0x97)<2u && nes_nr_vertical)',''))
        edit(s/'nes_run136.inc',('NES_M4_VERTICAL(nes_board_id)?0xbb:',''),('0xbe:nes_board_id','0xbf:nes_board_id'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1321')
                    data=data.replace(prefix+b'1321',prefix+b'1322')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    for step in sys.argv[2:] or ['board']:
        {'board':board,'arm':arm}[step](OUT/sys.argv[1])
