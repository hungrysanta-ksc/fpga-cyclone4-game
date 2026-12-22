# SPDX-License-Identifier: MIT
"""Share Bandai 16.4, 16.5 and 159 while preserving the original checkpoint formats."""
import sys,shutil
from prepare_boards1311 import PROBES,REPO,edit
from prepare_boards1355 import single_load_epoch
from prepare_boards1356 import predecode_offset

OUT=PROBES/'nes-window1357'
PRIOR=PROBES/'nes-window1356'
BASE=PRIOR/'arm01'
B16=PROBES/'nes-window1354/trial01/fit/inputs'
B159=PROBES/'nes-window1323/trial02/fit/inputs'
TREE='bnd'
NAME='nes-bnd.bi3'
MODES={'fcgx':66,'fcg':70,'b16e':74,'b159x':82,'b159':86}


def board(dst):
    b=dst/TREE
    shutil.copytree(B16,b)
    # Bit 4 selects 159. Bit 2 selects 128 KiB CHR, with reduced PRG
    # only for 16.4. Bit 3 is the 256-byte EEPROM profile.
    edit(b/'nes_rom_spi.sv',
         ('output reg fcg_eeprom,','output reg band159,fcg_eeprom,'),
         ("(fcg_eeprom ? 8'haa : fcg_small ? 8'hac : 8'hab) : 8'hd8",
          "(band159 ? 8'ha9 : fcg_eeprom ? 8'haa : fcg_small ? 8'hac : 8'hab) : 8'hdb"),
         ('begin fcg_small<=0;', 'begin band159<=0;fcg_small<=0;'),
         ('{fcg_eeprom,fcg_small}<=pending_arg[3:2];',
          '{band159,fcg_eeprom,fcg_small}<={pending_arg[4],|pending_arg[4:3],pending_arg[2]};'),
         ("(arg & 8'hf2)!=8'h42 || &arg[3:2]","(arg & 8'he2)!=8'h42 || (arg[3] && (arg[4] || arg[2]))"))
    predecode_offset(b)
    edit(b/'nes_spi_boot.sv',('output wire fcg_eeprom,','output wire band159,fcg_eeprom,'),
         ('.fcg_small(fcg_small)', '.band159(band159),.fcg_small(fcg_small)',3))
    edit(b/'nes_live_joint.sv',('wire ee_mem,','wire band_mem,ee_mem,'),
         ('reg fcg_meta,','reg band_meta,band159,fcg_meta,'),
         ('begin ee_meta','begin band_meta<=band_mem;band159<=band_meta;ee_meta'),
         ('loader_boot(.fcg_eeprom','loader_boot(.band159(band_mem),.fcg_eeprom'),
         ('rom_service(.fcg_small','rom_service(.band159(band159),.fcg_small'),
         ('local_memory(.chr_scan_address','local_memory(.band159(band159),.chr_scan_address'),
         ('native_frame(', 'native_frame(.band159(band159),'))
    sdc=b/'board.sdc'
    lines=[l for l in sdc.read_bytes().splitlines(True) if b'|fcg_meta}' in l]
    assert len(lines)==2
    sdc.write_bytes(sdc.read_bytes()+b''.join(l.replace(b'|fcg_small}',b'|band159}').replace(b'|fcg_meta}',b'|band_meta}') for l in lines))
    size="{!fcg_small,fcg_small,fcg_small && band159,17'd0}"
    single_load_epoch(b)
    edit(b/'nes_source_epoch207.sv',('input wire fcg_small,','input wire band159,fcg_small,'),
         ('This loader accepts 128 or 256 KiB PRG plus 128 KiB CHR-ROM.', 'BEGIN fixes the combined PRG and CHR-ROM size.'),
         ("(fcg_small ? 20'h40000 : 20'h80000)",size))
    edit(b/'nes_rom_boot.sv',('input wire fcg_small,','input wire band159,fcg_small,'),
         ('loader(.fcg_small','loader(.band159(band159),.fcg_small'),
         ("(fcg_small ? 20'h40000 : 20'h80000)",size),
         ('fcg_small ? check_address','fcg_small && !band159 ? check_address'),
         ('check_address[17] & ~fcg_small','check_address[17] & (~fcg_small | band159)'),
         ('raw_check_address[21] & ~fcg_small,fcg_small ?', 'raw_check_address[21] & (~fcg_small | band159),fcg_small && !band159 ?'))
    edit(b/'nes_rom_loader.sv',('input wire fcg_small,','input wire band159,fcg_small,'),
         ("fcg_small ? 20'h40000 : 20'h80000",size),
         ('writing_chr=fcg_small ?', 'writing_chr=fcg_small && !band159 ?'),
         ('loaded_bytes[17] & ~fcg_small','loaded_bytes[17] & (~fcg_small | band159)'),
         ('loaded_bytes<total','!count_complete'),
         ("loaded_bytes==total-1'b1","&loaded_bytes[16:0] && loaded_bytes[18:17]=={!fcg_small || band159,!fcg_small || !band159}"))
    edit(b/'nes_rom_service.sv',('input wire fcg_small,','input wire band159,fcg_small,'),
         ("fcg_small ? 25'h20000","fcg_small && !band159 ? 25'h20000"))
    edit(b/'nes_probe.sv',('input wire fcg_eeprom,','input wire band159,fcg_eeprom,'),
         ("mapper_flags(64'd16)","mapper_flags(band159 ? 64'd159 : 64'd16)"),
         ("fcg_small ? 21'h01ffff","fcg_small && !band159 ? 21'h01ffff"))
    edit(b/'nes_checkpoint_memory.sv',
         ('DEVICE_CHR=0) (','DEVICE_CHR=0) (input wire band159,'),
         ('|state_address[12:8]', '(|state_address[12:8] || (band159 && state_address[7]))',2))
    # Keep the previous fine-scroll row policy for each layout.
    edit(b/'nes_native_capture201.sv',('module nes_native_capture201(', 'module nes_native_capture201(input wire band159,'))
    edit(b/'nes_native_frame201.sv',('TILE_QUERY=1)(', 'TILE_QUERY=1)(input wire band159,'),
         ('compact(', 'compact(.band159(band159),'))
    shutil.copyfile(B159/'nes_native_compact181.sv',b/'nes_native_compact181.sv')
    edit(b/'nes_native_compact181.sv',('module nes_native_compact181(', 'module nes_native_compact181(input wire band159,'),
         ("|| row_fine==0 || row_fine!=last_fine+3'd1;", "|| (band159 && (row_fine==0 || row_fine!=last_fine+3'd1));"))
    cart(b)


def cart(b):
    path=b/'cart_nrom.sv'
    path.write_bytes(path.read_text().encode())
    old=(B159/'cart_nrom.sv').read_text()
    packed=old[old.index('wire narrow='):old.index('wire [63:0] state1=')].replace('narrow=!chr_mask','narrow=band159 && !chr_mask')
    edit(path,
        ('// Bandai LZ93D50, mapper 16.5.', '// Bandai 16 and 159.'),
        ('wire decode=', 'wire band159=flags[0];\nwire decode='),
        ('wire [63:0] state0=chr;',packed.rstrip()),
        ("state1={3'd0,reading", """state1=band159 ?
 {4'd0,reading,serial_out,sda,scl,data,pointer[6:0],count,phase,pending,enabled,latch,counter} :
 {3'd0,reading"""),
        ('34 && fcg_eeprom ?', '34 && fcg_eeprom && !narrow ?'),
        ('32:chr<=SaveStateBus_Din;',"""32:begin
    chr<=narrow ? restored_chr : SaveStateBus_Din;
    if(narrow){mirror,bank}<=SaveStateBus_Din[61:56];
   end"""),
        ('34:if(fcg_eeprom)', '34:if(fcg_eeprom && !narrow)'),
        ('   else {reading,serial_out',"""   else if(band159)begin
    {reading,serial_out,sda,scl,data,pointer[6:0],count,phase,pending,enabled,latch,counter}<=SaveStateBus_Din[59:0];
    pointer[7]<=0;
   end else {reading,serial_out"""),
        ('+:8]<=prg_din;', "+:8]<=prg_din & {~narrow,7'h7f};"),
        ('IDLE : CHIP;', 'IDLE : band159 ? ADDR : CHIP;'),
        ('CHIP,WRITE_DATA:begin data<={data[6:0],di};', 'CHIP,WRITE_DATA:begin data<=band159 ? {di,data[7:1]} : {data[6:0],di};'),
        ('ADDR:begin pointer<={pointer[6:0],di};count<=count+1\'b1;end',"""ADDR:begin
      if(!band159)pointer<={pointer[6:0],di};
      else if(count<7)pointer[6:0]<={di,pointer[6:1]};
      else begin reading<=di;data<=mapper_data_in;end
      count<=count+1'b1;
     end"""),
        ("serial_out<=data[7];data<={data[6:0],1'b0};",
         "serial_out<=band159 ? data[0] : data[7];data<=band159 ? {1'b0,data[7:1]} : {data[6:0],1'b0};"),
        ('CHIP:if(count==8)', 'CHIP:if(!band159 && count==8)'),
        ('phase<=reading ? READ_DATA : ADDR;', 'phase<=reading ? READ_DATA : band159 ? WRITE_DATA : ADDR;'),
        ('data<=mapper_data_in;count<=0;', 'if(!band159)data<=mapper_data_in;count<=0;'),
        ('ADDR:if(count==8)phase<=ACK_WRITE;', 'ADDR:if(count==8)phase<=band159 ? ACK_ADDR : ACK_WRITE;'),
        ('ACK_WRITE:begin count<=0;serial_out<=1;phase<=WRITE_DATA;end',
         'ACK_WRITE:begin if(!band159)count<=0;serial_out<=1;phase<=band159 ? IDLE : WRITE_DATA;end'),
        ("pointer<=pointer+1'b1;", "pointer<=(pointer+1'b1) & {~band159,7'h7f};"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        path=s/'nes_menu_diagnostic.c'
        table=next(l for l in path.read_text().splitlines() if l.startswith('static const unsigned char path_offset'))
        values=list(map(int,table.split('{')[1].split('}')[0].split(',')))
        assert {i+0x7c for i,v in enumerate(values) if v in (131,137)}=={0xa9,0xaa,0xab,0xac}
        offsets=','.join(str(131 if n==137 else n-7 if n>137 else n) for n in values)
        edit(path,(r'b159u\000b16u\000',r'bnd\000'),(table,table.split('{')[0]+'{'+offsets+'};'))
        loader='nes_h1_stm32.c' if mode=='debug' else 'nes_retail_preload1054.inc'
        edit(s/loader,(' if(nes_board_id==0xa9)image="/sd2snes/nes-b159u.bi3";',''))
        edit(s/'nes_mmc479.h',('nes_board_id==0xa9 ? (nes_cart_bytes==0x60000u ? 68u : 64u)',
                               'nes_board_id==0xa9 ? (nes_cart_bytes==0x60000u ? 84u : 80u)'))
        for chip in (0xa9,0xaa,0xab,0xac):
            edit(s/'nes_run136.inc',(f'[{chip:#x}-0x94]='+('0xc0' if chip==0xa9 else '0xd8'),f'[{chip:#x}-0x94]=0xdb'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1356')
                    data=data.replace(prefix+b'1356',prefix+b'1357')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':{'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
