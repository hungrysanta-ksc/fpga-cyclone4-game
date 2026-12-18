# SPDX-License-Identifier: MIT
"""One vertical-start MMC3 bitstream for PRG 128/256 KiB and CHR 256 KiB."""
import shutil
import sys

from prepare_boards1311 import PROBES, OUT as PREV, REPO, edit, bind_geometry

OUT = PROBES/'nes-window1312'
BASE = PREV/'pilot02'


def board(dst):
    b = dst/'m4v'
    shutil.copytree(PROBES/'nes-cart1138/fit-m4lv/inputs',b)
    bind_geometry(b,'m4','bb','98','97')
    prg_geometry(b)


def prg_geometry(b):
    edit(b/'nes_source_epoch207.sv',
         ('module nes_source_epoch207(', 'module nes_source_epoch207(input wire m4_small,'),
         ("loaded_bytes!=20'h80000","loaded_bytes!=(m4_small ? 20'h60000 : 20'h80000)"))
    # On the small board logical 0x20000 and 0x40000 start the two CHR
    # halves. Flip bit 17 in each direction when translating CHR addresses.
    edit(b/'nes_rom_boot.sv',
         ('module nes_rom_boot(', 'module nes_rom_boot(input wire m4_small,'),
         ('loader(.check_loaded','loader(.m4_small(m4_small),.check_loaded'),
         ("check_address < 20'h80000","check_address < (m4_small ? 20'h60000 : 20'h80000)"),
         ('check_address[18] ?', '(check_address[18] || (m4_small && check_address[17])) ?'),
         ("(22'h200000 | check_address[17:0])",
          "{4'h8,check_address[17]^m4_small,check_address[16:0]}"),
         ("(raw_check_address[21] ? 20'h40000 : 20'd0) | raw_check_address[17:0]",
          """{1'b0,raw_check_address[21] && (!m4_small || raw_check_address[17]),
       raw_check_address[17] ^ (raw_check_address[21] && m4_small),raw_check_address[16:0]}"""))
    edit(b/'nes_rom_loader.sv',
         ('input wire load_begin,','input wire m4_small,load_begin,'),
         ("wire [19:0] total=20'h80000;", """wire [19:0] total=m4_small ? 20'h60000 : 20'h80000;
 wire writing_chr=loaded_bytes[18] || (m4_small && loaded_bytes[17]);"""),
         ('loaded_bytes[18]?', 'writing_chr?',4),
         ("{4'h8,loaded_bytes[17:0]}","{4'h8,loaded_bytes[17]^m4_small,loaded_bytes[16:0]}"))
    edit(b/'nes_probe.sv', ('module nes_probe(', 'module nes_probe(input wire m4_small,'),
         ("21'h03ffff", "(m4_small ? 21'h01ffff : 21'h03ffff)"))
    edit(b/'cart_nrom.sv', ("mp[20:0] & 21'h3ffff","mp[20:0] & prg_mask"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire m4_small,'),
         ("cpumem_addr<25'h40000","cpumem_addr<(m4_small ? 25'h20000 : 25'h40000)"))


def arm(dst,mode):
    link=dst/mode/'link'
    shutil.copytree(BASE/mode/'link',link)
    src=link/'src'
    edit(src/'nes_menu_diagnostic.c',
         ("""    if(id==0x97 && (header[6]&1u))board="m4sv";
    if(id==0x98 && (header[6]&1u))board="m4lv";""",
          """    if(NES_M4_VERTICAL(id))board="m4v";"""))
    edit(src/'nes_mmc479.h',
         ('#define NES_BEGIN_SIZE (',"""// 0x97 and 0x98 also select the unmodified horizontal images.
#define NES_M4_VERTICAL(id) ((unsigned)((id)-0x97)<2u && nes_nr_vertical)
#define NES_BEGIN_SIZE (NES_M4_VERTICAL(nes_board_id) ? (nes_board_id==0x97 ? 68u : 64u) : """))
    edit(src/'nes_run136.inc',('0xba:nes_board_id','0xba:NES_M4_VERTICAL(nes_board_id)?0xbb:nes_board_id'))
    if mode=='debug':
        count=0
        for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
            orig=data=f.read_bytes()
            for p in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                count+=data.count(p+b'1311')
                data=data.replace(p+b'1311',p+b'1312')
            if orig!=data:
                f.write_bytes(data)
        assert count==7
    for f in src.glob('nes_*.c'):
        f.touch()


if __name__=='__main__':
    dest=OUT/sys.argv[1]
    if sys.argv[1]=='capture':
        import play_cart1137 as gun,play_cart1138 as pair
        gun.OUT=pair.OUT=OUT/'captures'
        gun.play('gun',1500)
        pair.play('dec',1800)
        pair.play('wood',1800)
    elif sys.argv[2]=='board':
        board(dest)
    elif sys.argv[2]=='arm':
        for mode in ('debug','release'):
            arm(dest,mode)
    else:
        raise ValueError(sys.argv[2])
