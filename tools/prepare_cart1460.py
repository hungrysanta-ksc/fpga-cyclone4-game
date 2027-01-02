# SPDX-License-Identifier: MIT
"""Add the small ELROM geometry to X5U with a latched BEGIN flag."""
from shutil import copytree
import sys
from prepare_boards1311 import edit,PROBES

BASE=PROBES/'nes-window1459'
OUT=PROBES/'nes-window1460'
ARM=OUT/'trial'
IMAGES=PROBES/'nes-window1458/images'

def board(b,*,signoff=True):
    copytree(IMAGES/'x5u/board',b)
    # Bit 3 only extends the 9c short-PRG family. Preserve the prior
    # preloaded (bit 0) and streamed modes and reject other combinations.
    edit(b/'nes_rom_spi.sv',
         ('output reg mz_ext,mz_small,','output reg mz_ext,mz_small,elrom,'),
         ('mz_ext<=0;mz_small<=0;', 'mz_ext<=0;mz_small<=0;elrom<=0;'),
         ('{mz_ext,mz_small}<={~pending_arg[6],pending_arg[2]}',
          '{mz_ext,mz_small,elrom}<={~pending_arg[6],pending_arg[2],pending_arg[3]}'),
         ("(mz_bound || (arg & 8'hba)!=8'h02)", "(mz_bound || ((arg & 8'hba)!=8'h02 && arg[7:1]!=7'h27))"))
    edit(b/'nes_spi_boot.sv',('output wire mz_ext,mz_small,','output wire mz_ext,mz_small,elrom,'),
         ('.mz_ext(mz_ext),','.mz_ext(mz_ext),.elrom(elrom),',3))
    edit(b/'nes_live_joint.sv',('wire ext_mem,mz_mem;', 'wire ext_mem,mz_mem,elrom_mem;'),
         ('reg ext_meta,mz_ext,mz_meta,mz_small;', 'reg ext_meta,mz_ext,mz_meta,mz_small,elrom_meta,elrom;'),
         ('mz_meta<=mz_mem;', 'elrom_meta<=elrom_mem;elrom<=elrom_meta;mz_meta<=mz_mem;'),
         ('.mz_small(mz_mem),','.mz_small(mz_mem),.elrom(elrom_mem),'))
    # Static strap, bound once before RUN. Only constrain the async input
    # to the first flop, exactly like mz_small. Stage two remains timed.
    path=b/'board.sdc'
    sync=[l.replace('|mz_small}','|elrom}').replace('|mz_meta}','|elrom_meta}')
          for l in path.read_text().splitlines() if '|mz_meta}' in l]
    assert len(sync)==2
    if signoff:
        with path.open('a') as f:f.write('\n'+'\n'.join(sync)+'\n')
    edit(b/'nes_probe.sv',('input wire mz_ext,mz_small,','input wire mz_ext,mz_small,elrom,'),
         ("mz_ext || !mz_small,18'h3ffff","mz_ext || !mz_small,!elrom,17'h1ffff"))
    edit(b/'cart_nrom.sv',('prg[18]&prg_mask[18],prg[17:0]', 'prg[18]&prg_mask[18],prg[17]&prg_mask[17],prg[16:0]'))
    for file in ['nes_rom_loader','nes_rom_boot','nes_source_epoch207']:
        path=b/(file+'.sv')
        edit(path,('input wire mz_ext,short_prg,','input wire mz_ext,short_prg,elrom,'),
             ("short_prg ? 22'h060000 : 22'h100000","elrom ? 22'h040000 : short_prg ? 22'h060000 : 22'h100000"))
        if file=='nes_source_epoch207':
            continue
        addr='check_address' if file=='nes_rom_boot' else 'loaded_bytes'
        edit(path,(f': short_prg ? {addr}[18] : {addr}[19];',
                   f': elrom ? {addr}[17] : short_prg ? {addr}[18] : {addr}[19];'),
             (f'&& {addr}[18],{addr}[17:0]', f'&& {addr}[18],!elrom && {addr}[17],{addr}[16:0]'))
    edit(b/'nes_rom_loader.sv',("short_prg ? 4'h2 : 4'h7","elrom ? 4'h1 : short_prg ? 4'h2 : 4'h7"))
    edit(b/'nes_rom_boot.sv',('loader(.mz_ext(mz_ext),','loader(.mz_ext(mz_ext),.elrom(elrom),'),
         (' : short_prg ? {raw_check_address[20:18]', ' : elrom ? {raw_check_address[20:17],raw_check_address[21],raw_check_address[16:0]} : short_prg ? {raw_check_address[20:18]'))

def firmware(mode):
    link=ARM/mode/'link'
    copytree(BASE/'trial'/mode/'link',link)
    src=link/'src'
    if mode=='debug':
        for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/name,('1459','1460',n))
    edit(src/'nes_cartridge_header.h',('c->prg_size==262144 && c->chr_size==131072 && !c->work_ram)return 0x9c;',
         '(c->prg_size==131072 || c->prg_size==262144) && c->chr_size==131072 && !c->work_ram)return 0x9c;'))
    edit(src/'nes_mmc479.h',(' unsigned i=nes_board_id-0x7cu;', ' if(nes_board_id==0x9c && nes_prg_bytes==131072)return 76u;\n unsigned i=nes_board_id-0x7cu;'))
    for path in src.glob('nes_*.c'):
        path.touch()

if __name__=='__main__':
    if 'board' in sys.argv:
        board(OUT/'board',signoff=False)
        board(OUT/'sync')
    if 'arm' in sys.argv:
        for mode in ('debug','release'):firmware(mode)
