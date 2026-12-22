# SPDX-License-Identifier: MIT
"""Use the existing BEGIN geometry to select CNROM, Color Dreams or MMC1B."""
import shutil,sys
from prepare_boards1311 import PROBES, REPO, edit
from prepare_boards1355 import single_load_epoch

OUT=PROBES/'nes-window1364'
PRIOR=PROBES/'nes-window1362'
BASE=PRIOR/'arm01'
CDX=PROBES/'nes-window1343/trial01/cdx'
S1=PROBES/'nes-window1329/trial01/s1u'
TREE='cs1'
NAME='nes-cs1.bi3'

def board(dst):
    b=dst/TREE
    shutil.copytree(CDX,b)
    assert (b/'sink-program.hex').read_bytes()==(S1/'sink-program.hex').read_bytes()
    single_load_epoch(b,vrc_comment=False)
    # cd_small now identifies the shared 128 KiB PRG wiring. Only MMC1
    # sets both this bit and nr_config[4]. No new CDC crossings.
    edit(b/'nes_rom_spi.sv',
         ("cd_small<=pending_arg[7];","cd_small<=pending_arg[7] || pending_arg[6:3]==4'b1000;"),
         ("&& arg[7:1]!=7'h25","&& arg[7:1]!=7'h25 && (arg & 8'hfa)!=8'h42"),
         ("(cd_small ? 8'haf","(cd_small && nr_config[4] ? (nr_config[1] ? 8'hae : 8'h94) : cd_small ? 8'haf"),
         ("8'hd1;","8'hdf;"))
    # For 160 KiB the split is 32+128 (CNROM) or 128+32 (MMC1).
    edit(b/'nes_rom_loader.sv',("total=cd ?","total=cd && !short_prg ?"))
    edit(b/'nes_rom_boot.sv',("check_pages<=cd ?","check_pages<=cd && !short_prg ?"))
    edit(b/'nes_spi_boot.sv',("content_lifetime(.wide_chr(nr_config[4:3]==2),.cd(cd_small)",
          "content_lifetime(.wide_chr(nr_config[4:3]==2),.cd(cd_small && !nr_config[1])"))
    edit(b/'nes_live_joint.sv',('rom_service(.wide_chr(nr_config[4:3]==2)',
         'rom_service(.wide_chr(nr_config[4:3]==2 && (!cd_small || nr_config[1]))'))
    # cd,wide_chr = 00/01 for small/large CNROM, 10/11 for 128+128/128+32.
    edit(b/'nes_rom_service.sv',('cd || wide_chr ||','(cd ^ wide_chr) ||',2))
    edit(b/'rtl/nes.v',('sprite_preview699 || bg_pattern_read','sprite_preview699 || (bg_pattern_read && !(mapper_flags[19] && mapper_flags[18]))'))
    for f in ('nes_native_frame201.sv','nes_native_raster181.sv','nes_patch_capture181.sv'):
        shutil.copyfile(S1/f,b/f)
    old=(b/'cart_nrom.sv').read_text()
    (b/'cart_nrom.sv').write_bytes(old.encode())
    mm=(S1/'cart_nrom.sv').read_text()
    part=mm[mm.index('wire [25:0] mapper_state;'):mm.index('assign prg_aout=')]
    part=part.replace('saved_state(mapper_state)','saved_state(serial_state)').replace('mapper_state;', 'serial_state;',1).replace('wire [31:0] state_padded=',"""wire serial=flags[19] && flags[18];
wire [25:0] mapper_state=serial ? serial_state : {20'd0,page};
wire [31:0] state_padded=""").replace('wire work_ram;',"""wire serial_nt,ram;
wire work_ram=serial && ram;
wire [16:0] chr_limit=flags[15] ? 17'h07fff : 17'h1ffff;""").replace(".nt_page(vram_a10),.ram_selected(work_ram)",".nt_page(serial_nt),.ram_selected(ram)")
    edit(b/'cart_nrom.sv',
         ('wire cd=flags[19];','wire cd=flags[19] && !flags[18];'),
         (old[old.index('assign SaveStateBus_Dout='):old.index('assign prg_aout=')],part),
         ("    cd ? (prg_ain", """    serial ? (work_ram ? (25'h3c0000 | prg_ain[12:0]) : prg_ain[15] ? {8'd0,prg[16:0]} : 25'h3fffff) :
    cd ? (prg_ain"""),
         ('assign prg_allow=', 'assign prg_allow=work_ram || '),
         ('assign prg_conflict=', 'assign prg_conflict=!serial && '),
         ('assign game148_hint_physical=',"assign game148_hint_physical=serial ? (22'h200000 | (prediction & chr_limit)) : "),
         ('assign vram_a10=', 'assign vram_a10=serial ? serial_nt : '),
         (" : {5'h10,bank,", " : serial ? (22'h200000 | (chr & chr_limit)) : {5'h10,bank,"),
         ('assign has_savestate=1;\nassign {irq,','assign {'))
    with (b/'cart_nrom.sv').open('a') as f:f.write('\n'+mm[mm.index('// MMC1B,'):])

def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        path=s/'nes_menu_diagnostic.c'
        table=next(l for l in path.read_text().splitlines() if l.startswith('static const unsigned char path_offset'))
        values=list(map(int,table.split('{')[1].split('}')[0].split(',')))
        assert {i+0x7c for i,v in enumerate(values) if v in (19,81)}=={0x81,0xaf,0x9b,0x94,0xae}
        offsets=','.join(str(19 if n==81 else n-4 if n>81 else n) for n in values)
        edit(path,(r'cdx\000',r'cs1\000'),(r's1u\000',''),(table,table.split('{')[0]+'{'+offsets+'};'))
        edit(s/'nes_run136.inc',('=0xc5','=0xdf',2),('0xd1','0xdf',2))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1362')
                    data=data.replace(prefix+b'1362',prefix+b'1364')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    {'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
