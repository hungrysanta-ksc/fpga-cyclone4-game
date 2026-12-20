# SPDX-License-Identifier: MIT
"""Share CNROM and Color Dreams with their original checkpoint encodings."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1343'
PRIOR=PROBES/'nes-window1342'
BASE=PRIOR/'arm01'
CN=PROBES/'nes-cart1127/fit-m3/inputs'
CD=PROBES/'nes-cart1146/fit-cd11/inputs'
TREE='cdx'
NAME='nes-cdx.bi3'


OLD=PRIOR/'trial03/cdu'
WIDE=PROBES/'nes-cart1111/fit-cn128/inputs'


def board(dst):
    b=dst/TREE
    shutil.copytree(OLD,b)
    # Use the reserved 10 mask only for 32K+128K vertical, bus-conflict CNROM.
    # Never silently start on the two-mode board when 0x9b is requested.
    edit(b/'nes_rom_spi.sv',
         ("8'haf : 8'h81) : 8'hd0", "8'haf : nr_config[4:3]==2 ? 8'h9b : 8'h81) : 8'hd1"),
         ("&& arg[7:1]!=7'h41", "&& arg[7:1]!=7'h41 && arg[7:1]!=7'h25"))
    edit(b/'cart_nrom.sv',
         ("wire [1:0] mask=flags[18:17];","wire [3:0] mask=flags[18:17]==2 ? 4'hf : {2'b0,flags[18:17]};"),
         ("{4'd0,prg_din[1:0]&mask}", "{2'd0,prg_din[3:0]&mask}"),
         ("{2'b00,page[1:0]}", "page[3:0]"),("{4'd0,mask}", "{2'd0,mask}"))
    edit(b/'nes_rom_service.sv',
         ("module nes_rom_early(input wire cd,", "module nes_rom_early(input wire wide_chr,input wire cd,"),
         ("(cd || ~|ppu", "(cd || wide_chr || ~|ppu",2))
    edit(b/'nes_live_joint.sv',("rom_service(.cd(cd_small)", "rom_service(.wide_chr(nr_config[4:3]==2),.cd(cd_small)"))
    edit(b/'nes_spi_boot.sv',("content_lifetime(.cd(cd_small)", "content_lifetime(.wide_chr(nr_config[4:3]==2),.cd(cd_small)"))
    edit(b/'nes_source_epoch207.sv',
         ("nes_source_epoch207(input wire cd,", "nes_source_epoch207(input wire wide_chr,input wire cd,"),
         ("20'h40000 : !(", "20'h40000 : wide_chr ? loaded_bytes!=20'h28000 : !("),
         ("// This loader accepts exactly256KiB PRG+128KiB CHR-ROM, including its32KiB", "// Check the complete ROM size for the configured family."),
         ("// mirror mode. A future CHR-RAM loader must change this admission contract.",""))
    edit(b/'nes_rom_loader.sv',
         ("wire [19:0] total=cd ? 20'h40000 :", "wire wide_chr=bank_mask==2;\n wire [19:0] total=cd ? 20'h40000 : wide_chr ? 20'h28000 :"),
         ("(loaded_bytes[15] ||", "((wide_chr && |loaded_bytes[17:16]) || loaded_bytes[15] ||"),
         (" : pattern ? {7'h40,", " : wide_chr && pattern ? {5'h10,loaded_bytes[16:15]-2'd1,loaded_bytes[14:0]} : pattern ? {7'h40,"))
    edit(b/'nes_rom_boot.sv',
         ("reg [6:0] check_pages;", "wire wide_chr=bank_mask==2;\n reg [6:0] check_pages;"),
         ("check_pages<=cd ? 7'd32 :", "check_pages<=cd ? 7'd32 : wide_chr ? 7'd20 :"),
         (" : (check_address[15] ||", " : wide_chr && |check_address[17:15] ? {5'h10,check_address[16:15]-2'd1,check_address[14:0]} : (check_address[15] ||"),
         (" : raw_check_address[21] ?", " : wide_chr && raw_check_address[21] ? {2'd0,{1'b0,raw_check_address[16:15]}+3'd1,raw_check_address[14:0]} : raw_check_address[21] ?"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"cdu\0"',r'"cdx\0"',2),(r'"cn128\0"',r'"cdx\0"'))
        edit(s/'nes_run136.inc',("0xaf) ? 0xd0", "0xaf) ? 0xd1"),
             ("[0xa6-0x94]=0xc8","[0x9b-0x94]=0xd1,[0xa6-0x94]=0xc8"))
        # Both sending BEGIN and validating its response must derive the same
        # geometry. Avoid duplicating the entire switch at both call sites.
        header=s/'nes_mmc479.h'
        prefix='#define NES_BEGIN_SIZE '
        before=next(line for line in header.read_text().splitlines() if line.startswith(prefix))
        expr=before[len(prefix):].replace('nes_board_id==0x96 ? 72u', '(nes_board_id==0x96 || nes_board_id==0x9b) ? 72u')
        assert 'nes_board_id==0x9b' in expr
        edit(header,(before, """static __attribute__((noinline,unused)) unsigned nes_begin_geometry(void) {
 return """+expr+""";
}
#define NES_BEGIN_SIZE nes_begin_geometry()"""))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1342')
                    data=data.replace(prefix+b'1342',prefix+b'1343')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    trial=OUT/sys.argv[1]
    if sys.argv[2]=='arm':arm(trial)
    elif sys.argv[2]=='board':board(trial)
    else:raise ValueError(sys.argv[2])
