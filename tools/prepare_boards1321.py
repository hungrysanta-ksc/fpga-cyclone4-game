# SPDX-License-Identifier: MIT
"""Retain sprites on rows with PPUMASK 0x10, reserve raw for real splits."""
import shutil,sys
from prepare_boards1311 import edit
from test_boards1321 import BASE,OUT,PRIOR


def board(root):
    b=root/'m4h'
    shutil.copytree(BASE,b)
    # A write is accepted only below total. In PRG mode its address is
    # below 256 KiB, and the lower 17 bits are shared by both memories.
    edit(b/'nes_rom_loader.sv',
         ("writing_chr?{4'h8,loaded_bytes[17]^m4_small,loaded_bytes[16:0]}:{2'd0,loaded_bytes};",
          "{writing_chr,3'b000,loaded_bytes[17]^(writing_chr && m4_small),loaded_bytes[16:0]};"))
    # The readback port has the same native address mapping. Keep bits
    # 16:0 off the PRG/CHR select path before pin permutation.
    edit(b/'nes_rom_boot.sv',
         ("""wire [21:0] physical_check_address=(check_address[18] || (m4_small && check_address[17])) ?
     {4'h8,check_address[17]^m4_small,check_address[16:0]} : {2'b0,check_address};""",
          """wire check_chr=check_address[18] || (m4_small && check_address[17]);
 wire [21:0] physical_check_address={check_chr,3'b000,
     check_address[17]^(check_chr && m4_small),check_address[16:0]};"""))
    edit(b/'nes_native_frame201.sv',
         (' wire non_backdrop,blank_no_fetch;',''),
         (' nes_native_planes165 fetch(',''' wire non_backdrop,blank_no_fetch;
 // Whole lines with no BG use the transparent map row. Retain sprite
 // fetches and only substitute the missing background read.
 wire blank_verified=m4_small && blank_no_fetch;
 nes_native_planes165 fetch('''),
         ('.display_mask(display_mask),.row_commit(row_commit),.row_patched(row_patched),',
          '.display_mask(display_mask),.row_commit(row_commit),.row_patched(row_patched || blank_verified),'),
         ('raster_patch || compact_patch || fetch_patch','raster_patch || compact_patch || (fetch_patch && !blank_verified)'),
         ('nes_native_raster181 raster(', 'nes_native_raster181 raster(.m4_small(m4_small),'))
    edit(b/'nes_native_raster181.sv',
         ('module nes_native_raster181(', 'module nes_native_raster181(input wire m4_small,'),
         ("((line_mask & 8'hf9)==0 && !row_bad && !non_backdrop)",
          "(!row_bad && (((line_mask & 8'hf9)==0 && !non_backdrop) || (m4_small && line_mask==8'h10)))"),
         ('assign row_needs_patch=row_bad || (!line_mask[3] && non_backdrop);',
          '''// Sprite-only rows clip the first eight pixels. If the current
 // picture does not clip OBJ, preserve the original blank/raw decision.
 wire keep_obj=m4_small && line_mask[4] && !normal_mask[2];
 assign row_needs_patch=row_bad || (!line_mask[3] && !keep_obj && non_backdrop);'''),
         ('line_mask[4] && line_mask[3],line_mask[3],','keep_obj || (line_mask[4] && line_mask[3]),line_mask[3],'))
    edit(b/'nes_native_compact181.sv',
         ('blank_no_fetch && column==0;', 'blank_no_fetch && (m4_small || column==0);'),
         ('row_bad || (column!=33 && !empty_row) || split_first_band;',
          '(row_bad || column!=33 || split_first_band) && !(empty_row && (m4_small || !row_bad));'))


def arm(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(PRIOR/'trial02'/mode/'link',link)
        src=link/'src'
        edit(src/'nes_planner211.c',
             ('/* Mask zero is emitted only after checking all 256 settled pixels. */',
              '/* Mask 0x10 retains OBJ over the reserved transparent map row. */'),
             ('(uint8_t)(s->raster[y]>>36)==0 && !patched(s,y)',
              '((uint8_t)(s->raster[y]>>36)&0xef)==0 && !patched(s,y)'),
             ('   backdrop_used=true;', '''   if((s->raster[y]&(UINT64_C(1)<<40)) && (nes_board_id!=0x97 || (p->display_mask&4)))return fail(p,3);
   backdrop_used=true;'''))
        if mode=='debug':
            count=0
            for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1320')
                    data=data.replace(prefix+b'1320',prefix+b'1321')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in src.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    for step in sys.argv[2:] or ['board','arm']:
        {'board':board,'arm':arm}[step](OUT/sys.argv[1])
