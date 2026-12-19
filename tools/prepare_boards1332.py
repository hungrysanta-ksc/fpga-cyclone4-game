# SPDX-License-Identifier: MIT
"""Combine large VRC4 profiles with equal-sized PRG and CHR ROMs."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1332'
PRIOR=PROBES/'nes-window1331'
BASE=PRIOR/'arm02'
VRC4E=PROBES/'nes-cart1148/carry-v23l/inputs'
VRC4D=PROBES/'nes-cart1118/fit-vrc4d/inputs'
TREE='v4l'
NAME='nes-v4l.bi3'


def cross(dst):
    from check_cart1102 import menu
    for name,base,other in [('v23l',VRC4E,VRC4D),('vrc4d',VRC4D,VRC4E)]:
        shutil.copytree(base,dst/name)
        shutil.copyfile(other/'sink-program.hex',dst/name/'sink-program.hex')
    for name in ('v23l','vrc4d'):
        menu(dst,[name],settle=name=='vrc4d',client_root=PROBES)
        for f in dst.glob('menu-*.log'):
            shutil.copyfile(f,dst/(name+'-'+f.name))


def board(dst):
    b=dst/TREE
    shutil.copytree(VRC4E,b)
    # E8..EB share one response driver. Do not gate its pins with opcode bits 0/1.
    edit(b/'nes_plan_spi200.sv',
         ("wire ours=header963||command==8'he8||command==8'he9||command==8'hea;",
          "(* keep *) wire ours=command[7:2]==6'b111010;"))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'hb2,","snapshot<={8'ha2,",2))
    bind_geometry(b,'vrc','c7','a2','b2',selector_only=True)
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire vrc_small,'),
         (".mapper_flags(64'd4)",".mapper_flags({49'd0,vrc_small,14'd4})"))
    edit(b/'cart_nrom.sv',
         ('.checkpoint(Savestate_MAPRAMactive)', '.vrc4e(flags[14]),.checkpoint(Savestate_MAPRAMactive)'),
         ('input wire checkpoint,state_write,','input wire vrc4e,checkpoint,state_write,'),
         ('wire a0=cpu[2], a1=cpu[3];','wire a0=vrc4e ? cpu[2] : cpu[3], a1=vrc4e ? cpu[3] : cpu[2];'))


def recent(src):
    # Keep the selector and run entry points independently executable under LTO.
    edit(src/'nes_menu_diagnostic.c',*[('bool '+fn+'(', '__attribute__((noinline)) bool '+fn+'(')
                                       for fn in ('nes_menu_select_rom','nes_menu_diagnostic_run')])
    # Browser, recent and favourite entry points all use a full SD path.
    main=src/'main.c'
    text=main.read_text()
    start=text.index('          printf("Selected name: %s',text.index('case SNES_CMD_LOADROM:'))
    end=text.index('        case SNES_CMD_SETRTC:',start)
    block=text[start:end]
    assert text.count(block)==3
    text=text.replace(block,'          goto launch_selected;\n')
    # FatFS f_gets(...,255,...) must consume the trailing NUL as well.
    # As for eGBC, update before reconfiguration, outside NES SD write locks.
    block=block.replace('            if(!nes_menu_diagnostic_run(file_lfn)) {',
                        '''            if(strlen((const char*)file_lfn)<=253)
              cfg_add_listed_game(LAST_FILE, file_lfn, true);
            if(!nes_menu_diagnostic_run(file_lfn)) {''')
    text=text.replace('          goto launch_selected;\n','        launch_selected:\n'+block,1)
    suppressed='nes_menu_diagnostic_pending()?0:cfg_dump_listed_games_for_snes(LAST_FILE,'
    assert text.count(suppressed)==1
    main.write_text(text.replace(suppressed,'cfg_dump_listed_games_for_snes(LAST_FILE,'))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        recent(s)
        edit(s/'nes_menu_diagnostic.c',(r'"vrc4d\0"',r'"v4l\0"'),(r'"v23l\0"',r'"v4l\0"'))
        edit(s/'nes_run136.inc',('[0x94-0x94]=0xc5','[0xa2-0x94]=0xc7,[0xb2-0x94]=0xc7,[0x94-0x94]=0xc5'))
        edit(s/'nes_mmc479.h',('nes_board_id==0xb1||','nes_board_id==0xb2||nes_board_id==0xb1||'),
             ('nes_board_id==0xb3||','nes_board_id==0xa2||nes_board_id==0xb3||'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1331')
                    data=data.replace(prefix+b'1331',prefix+b'1332')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    {'cross':cross,'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
