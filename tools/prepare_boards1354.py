# SPDX-License-Identifier: MIT
"""Merge Bandai 16.5 EEPROM with the two 16.4 FCG profiles."""
import sys
import shutil
from prepare_boards1311 import PROBES, REPO, edit

OUT=PROBES/'nes-window1354'
PRIOR=PROBES/'nes-window1352'
BASE=PRIOR/'arm02'
EEP=PROBES/'nes-cart1143/fit-b16e/inputs'
FCG=PROBES/'nes-window1311/pilot03/fit/inputs'
TREE='b16u'
NAME='nes-b16u.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(FCG,b)
    edit(b/'nes_rom_spi.sv',
         ('output reg fcg_small,','output reg fcg_eeprom,fcg_small,'),
         ("(fcg_small ? 8'hac : 8'hab) : 8'hba","(fcg_eeprom ? 8'haa : fcg_small ? 8'hac : 8'hab) : 8'hd8"),
         ('fcg_small<=0;','fcg_small<=0;fcg_eeprom<=0;'),
         ('fcg_small<=pending_arg[2];','{fcg_eeprom,fcg_small}<=pending_arg[3:2];'),
         ("(arg & 8'hfa)!=8'h42","(arg & 8'hf2)!=8'h42 || &arg[3:2]"))
    edit(b/'nes_spi_boot.sv',('output wire fcg_small,','output wire fcg_eeprom,fcg_small,'),
         ('control(.fcg_small','control(.fcg_eeprom(fcg_eeprom),.fcg_small'))
    edit(b/'nes_live_joint.sv',('wire fcg_mem;', 'wire ee_mem,fcg_mem;'),
         ('reg fcg_meta,fcg_small;', 'reg fcg_meta,fcg_small,ee_meta,fcg_eeprom;'),
         ('fcg_meta<=fcg_mem;', 'ee_meta<=ee_mem;fcg_eeprom<=ee_meta;fcg_meta<=fcg_mem;'),
         ('loader_boot(.fcg_small','loader_boot(.fcg_eeprom(ee_mem),.fcg_small'))
    sdc=b/'board.sdc'
    with sdc.open('a') as f:
        for line in sdc.read_text().splitlines():
            if '|fcg_meta}' in line:
                print(line.replace('|fcg_small}', '|fcg_eeprom}').replace('|fcg_meta}', '|ee_meta}'),file=f)
    edit(b/'nes_probe.sv',('input wire fcg_small,','input wire fcg_eeprom,fcg_small,'),
         ('.prg_mask(','.fcg_eeprom(fcg_eeprom),.prg_mask('))
    edit(b/'rtl/nes.v',('input  [20:0] prg_mask,','input fcg_eeprom, input [20:0] prg_mask,'),
         ('cart_top multi_mapper (','cart_top multi_mapper (.fcg_eeprom(fcg_eeprom),'))
    shutil.copyfile(EEP/'cart_nrom.sv',b/'cart_nrom.sv')
    edit(b/'cart_nrom.sv',
         ('module cart_top(', 'module cart_top(input wire fcg_eeprom,'),
         ('wire port_write=prg_write && prg_ain[15]',"""wire decode=fcg_eeprom ? prg_ain[15] : prg_ain[15:13]==3;
wire port_write=fcg_eeprom && prg_write && prg_ain[15]"""),
         ('? state1 : SaveStateBus_Adr==34 ?',"""? (fcg_eeprom ? state1 :
 {40'd0,mirror,bank,pending,enabled,counter}) : SaveStateBus_Adr==34 && fcg_eeprom ?"""),
         ('34:{mirror,bank}', '34:if(fcg_eeprom){mirror,bank}'),
         ('33:{reading,serial_out','33:if(!fcg_eeprom){mirror,bank,pending,enabled,counter}<=SaveStateBus_Din[23:0];\n   else {reading,serial_out'),
         ('if(prg_write && prg_ain[15])case','if(prg_write && decode)case'),
         ('counter<=latch;', 'if(fcg_eeprom)counter<=latch;'),
         ('11:latch[7:0]<=prg_din;', '11:if(fcg_eeprom)latch[7:0]<=prg_din;else counter[7:0]<=prg_din;'),
         ('12:latch[15:8]<=prg_din;', '12:if(fcg_eeprom)latch[15:8]<=prg_din;else counter[15:8]<=prg_din;'),
         ('13:begin','13:if(fcg_eeprom)begin'),
         ("prg_ain[14] ? 4'hf : bank,", "(prg_ain[14] ? 4'hf : bank) & prg_mask[17:14],"),
         ('assign prg_bus_write=prg_ain','assign prg_bus_write=fcg_eeprom && prg_ain'),
         ('game158_preview_write && prg_ain[15]', 'game158_preview_write && decode'),
         ("4'h8,hint,", "4'h8,hint & chr_mask[17:10],"),
         ('+:8],chr_ain_orig[9:0]', '+:8] & chr_mask[17:10],chr_ain_orig[9:0]'))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'b16e\000f16\000',r'b16u\000'),
             ('148,153,153,23,87,19,23,121,121,121,157,31,163,111,167,167',
              '148,148,148,23,87,19,23,121,121,121,153,31,159,111,163,163'))
        # AA and the legacy AB redirect already point at the same board.
        loader='nes_h1_stm32.c' if mode=='debug' else 'nes_retail_preload1054.inc'
        edit(s/loader,(' if(nes_board_id==0xab)image="/sd2snes/nes-f16.bi3";',''))
        edit(s/'nes_mmc479.h',('[0xab-0x7c]=64','[0xaa-0x7c]=72,[0xab-0x7c]=64'))
        edit(s/'nes_run136.inc',('[0xab-0x94]=0xba,[0xac-0x94]=0xba',
                                 '[0xaa-0x94]=0xd8,[0xab-0x94]=0xd8,[0xac-0x94]=0xd8'))
        # AA and AB have the same state length but incompatible word 33.
        # Validate the resolved wiring before either staging or resuming.
        edit(s/'nes_savefile.c',('    return ((nes_board_id==0xa4', '''    extern uint8_t nes_cart_battery;
    if((nes_board_id==0xaa || nes_board_id==0xab) &&
       nes_cart_battery!=(nes_board_id==0xaa ? 2 : 0)) return 0;
    return ((nes_board_id==0xa4'''))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1352')
                    data=data.replace(prefix+b'1352',prefix+b'1354')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    {'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
