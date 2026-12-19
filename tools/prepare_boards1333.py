# SPDX-License-Identifier: MIT
"""Combine FME-7 boards with 128 or 256 KiB CHR and independent left clipping."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1333'
PRIOR=PROBES/'nes-window1332'
BASE=PRIOR/'arm03'
SMALL=PROBES/'nes-cart1124/clip-fm1/inputs'
LARGE=PROBES/'nes-cart1103/fit01/inputs'
TREE='f7u'
NAME='nes-f7u.bi3'


def cross(dst):
    from check_cart1102 import menu
    for name,base,other in [('fm1',SMALL,LARGE),('fme',LARGE,SMALL)]:
        shutil.copytree(base,dst/name)
        shutil.copyfile(other/'sink-program.hex',dst/name/'sink-program.hex')
    for name in ('fm1','fme'):
        menu(dst,[name],settle=name=='fme',client_root=PROBES)
        for f in dst.glob('menu-*.log'):
            shutil.copyfile(f,dst/(name+'-'+f.name))


def program():
    # Validate all 16 bits. CMP sets carry on an exact match and LDA
    # preserves it for the caller. No stack or indexed lookup needed.
    b=bytearray.fromhex((SMALL/'sink-program.hex').read_text())
    before=bytes.fromhex('48 29 f9 ff c9 18 00 d0 11 68 4a 29 03 00 da aa bf 5d 9a 00 29 ff 00 fa 38 6b 68 18 6b 11 10 01 00 00')
    code=b''.join(bytes((0xc9,mask,0,0xd0,4,0xa9,value,0,0x6b))
                  for mask,value in ((30,0),(24,17),(28,1),(26,16)))+bytes((0x18,0x6b))
    assert b[0x1a40:0x1a40+len(code)]==before.ljust(len(code),b'\xff')
    b[0x1a40:0x1a40+len(code)]=code
    return bytes(b)


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    shutil.copyfile(SMALL/'nes_native_raster181.sv',b/'nes_native_raster181.sv')
    (b/'sink-program.hex').write_bytes((program().hex('\n')+'\n').encode())
    edit(b/'nes_plan_spi200.sv',
         ("wire ours=header963||command==8'he8||command==8'he9||command==8'hea;",
          "(* keep *) wire ours=command[7:2]==6'b111010;"))
    bind_geometry(b,'fm','c8','93','a6')
    size="(fm_small ? 20'h40000 : 20'h60000)"
    edit(b/'nes_source_epoch207.sv',
         ('module nes_source_epoch207(', 'module nes_source_epoch207(input wire fm_small,'),
         ("loaded_bytes!=20'h60000","loaded_bytes!="+size))
    edit(b/'nes_rom_boot.sv',('module nes_rom_boot(', 'module nes_rom_boot(input wire fm_small,'),
         ('loader(.check_loaded','loader(.fm_small(fm_small),.check_loaded'),
         ("check_address < 20'h60000","!check_address[19] && !(check_address[18] && (fm_small || check_address[17]))"))
    edit(b/'nes_rom_loader.sv',('input wire load_begin,','input wire fm_small,load_begin,'),
         ("wire [19:0] total=20'h60000;", "wire [19:0] total="+size+";"),
         ("loaded_bytes<total","!count_complete"),
         ("loaded_bytes==total-1'b1","&loaded_bytes[16:0] && loaded_bytes[18:17]=={!fm_small,fm_small}"))
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire fm_small,'),
         ("20'h3ffff","{2'b00,!fm_small,17'h1ffff}"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire fm_small,'),
         ("22'h240000", "(fm_small ? 22'h220000 : 22'h240000)",2))
    edit(b/'cart_nrom.sv',('256 KiB CHR ROM','128/256 KiB CHR ROM'),
         ("4'h8,hint,","4'h8,hint & chr_mask[17:10],"),
         ("4'h8,pattern,","4'h8,pattern & chr_mask[17:10],"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"fm1\0"',r'"f7u\0"'),(r'"fme\0"',r'"f7u\0"'))
        edit(s/'nes_run136.inc',('[0xa2-0x94]=0xc7','[0xa6-0x94]=0xc8,[0xa2-0x94]=0xc7'),
             ('unsigned initial=nes_board_id==0x89','unsigned initial=nes_board_id==0x93 ? 0xc8 : nes_board_id==0x89'))
        edit(s/'nes_mmc479.h',('nes_board_id==0xb2||','nes_board_id==0xa6||nes_board_id==0xb2||'),
             ('nes_board_id==0xa2||','nes_board_id==0x93||nes_board_id==0xa2||'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1332')
                    data=data.replace(prefix+b'1332',prefix+b'1333')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    {'cross':cross,'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
