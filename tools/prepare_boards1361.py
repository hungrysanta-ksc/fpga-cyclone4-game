# SPDX-License-Identifier: MIT
"""MMC3 and MMC6 share one image. BEGIN 0x5a/5b selects MMC6."""
from prepare_boards1311 import PROBES,REPO,edit
from prepare_boards1356 import MODES as MMC3
import shutil,sys
PRIOR=PROBES/'nes-window1360'
BASE=PRIOR/'arm01'
OUT=PROBES/'nes-window1361'
M=PROBES/'nes-window1356/trial03/mcu'
H=PROBES/'nes-cart1108/fit-hkrom/inputs'
TREE='m36'
NAME='nes-m36.bi3'
MODES={**MMC3,'hkrom':90}

def board(dst):
    b=dst/TREE
    shutil.copytree(M,b)
    for n in ('nes_native_frame201.sv','nes_native_raster181.sv','nes_patch_capture181.sv'):
        shutil.copyfile(H/n,b/n)
    edit(b/'nes_probe.sv',("49'd0,(wide","42'd0,wide && tv_horizontal,6'd0,(wide"),
         ("wide && !tv_small,wide,","wide && !tv_small && !tv_horizontal,wide,"))
    # Use the same external checkpoint lanes. Bits 3:1 stay zero on MMC3.
    edit(b/'cart_nrom.sv',("MMC3 mapper(","MMC3 mapper(.zero_half(prg_bus_write),"),
         ("{17'd0,flags[14]", "{10'd0,flags[21],6'd0,flags[14]"),
         ("assign prg_dout = pd;","assign prg_dout = 8'd0;"),
         ("assign prg_bus_write = '0;",""),("module MMC3 (","module MMC3 (output wire zero_half,"),
         ("irq_reg <= {6'd0,SaveStateBus_Din[0]};","""irq_reg <= {6'd0,SaveStateBus_Din[0]};
          {ram6_enabled,ram6_enable,ram6_protect} <= SaveStateBus_Din[3:1];"""),
         ("3'b00_0: {chr_a12_invert, prg_rom_bank_mode, ram6_enabled, bank_select} <= {prg_din[7:5], prg_din[2:0]};","""3'b00_0: begin
                       {chr_a12_invert,prg_rom_bank_mode,ram6_enabled,bank_select} <= {prg_din[7:5],prg_din[2:0]};
                       if(MMC6 && !prg_din[5]) {ram_enable,ram_protect,ram6_enable,ram6_protect} <= 0;
                     end"""),
         ("3'b01_1: {ram_enable,","3'b01_1: if(!MMC6 || ram6_enabled) {ram_enable,"),
         ("{6'd0,irq_reg[0]}","{3'd0,MMC6 ? {ram6_enabled,ram6_enable,ram6_protect} : 3'd0,irq_reg[0]}"),
         ("assign ram_enable_a =", """assign zero_half=MMC6 && enable && prg_read && !prg_write && prg_ain[15:12]==4'h7 &&
                   ram6_enabled && (ram_enable[3] || ram6_enable) && !ram_enable_a;
assign ram_enable_a ="""))
    edit(b/'nes_rom_spi.sv',("(wide ? (tv_small ? 8'h8b", "(wide && tv_horizontal ? 8'h99 : wide ? (tv_small ? 8'h8b"),
         ("8'hda;","8'hdd;"),("(arg[3] && (arg[4] || arg[2]))","(arg[3] && arg[2])"))
    edit(b/'nes_spi_boot.sv',('(.wide(wide),.tv_small(tv_small)','(.tv_horizontal(tv_horizontal),.wide(wide),.tv_small(tv_small)',2))
    edit(b/'nes_live_joint.sv',('rom_service(.wide(wide)','rom_service(.tv_horizontal(tv_horizontal),.wide(wide)'))
    for n in ('nes_rom_service','nes_rom_loader','nes_source_epoch207','nes_rom_boot'):
        edit(b/(n+'.sv'),('input wire wide,tv_small','input wire tv_horizontal,wide,tv_small'))
    edit(b/'nes_rom_service.sv',("tv_small ? 25'h40000","(tv_small || tv_horizontal) ? 25'h40000"))
    for n in ('nes_rom_loader','nes_source_epoch207','nes_rom_boot'):
        edit(b/(n+'.sv'),('{wide && !tv_small,wide || !tv_small,tv_small,17', '{wide && !tv_small,(wide ? (!tv_horizontal) : !tv_small),tv_small,17'))
    for n,a in [('nes_rom_loader','loaded_bytes'),('nes_rom_boot','check_address')]:
        edit(b/(n+'.sv'),(f'(tv_small ? {a}[18]',f'((tv_small || tv_horizontal) ? {a}[18]'),
             (f'wide && !tv_small && {a}[18]',f'wide && !tv_small && !tv_horizontal && {a}[18]'))
    edit(b/'nes_rom_loader.sv',("tv_small ? 3'd2 : 3'd5","tv_small ? 3'd2 : tv_horizontal ? 3'd3 : 3'd5"))
    edit(b/'nes_rom_boot.sv',("loader(.wide(wide)","loader(.tv_horizontal(tv_horizontal),.wide(wide)"),
         ('wide && !tv_small && raw_check_address','wide && !tv_small && !tv_horizontal && raw_check_address'),
         ('wide && (tv_small ? raw_check_address','wide && ((tv_small || tv_horizontal) ? raw_check_address'))

def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        path=s/'nes_menu_diagnostic.c'
        table=next(l for l in path.read_text().splitlines() if l.startswith('static const unsigned char path_offset'))
        values=list(map(int,table.split('{')[1].split('}')[0].split(',')))
        assert {i+0x7c for i,v in enumerate(values) if v in (0,93)}=={0x7c,0x8b,0x89,0x96,0x99}
        offsets=','.join(str(0 if n==93 else n-6 if n>93 else n) for n in values)
        edit(path,(r'mcu\000',r'm36\000'),(r'hkrom\000',''),(table,table.split('{')[0]+'{'+offsets+'};'))
        edit(s/'nes_mmc479.h',('[0x7c-0x7c]=80','[0x99-0x7c]=88,[0x7c-0x7c]=80'))
        edit(s/'nes_run136.inc',('? 0xda :','? 0xdd :',2),('[0xa9-0x94]=0xdb','[0x99-0x94]=0xdd,[0xa9-0x94]=0xdb'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1360')
                    data=data.replace(prefix+b'1360',prefix+b'1361')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':{'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
