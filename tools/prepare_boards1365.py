# SPDX-License-Identifier: MIT
"""Share MMC3, TxSROM and fixed 16/32 KiB PRG. Preserve all existing BEGIN bytes."""
import shutil,sys
from prepare_boards1311 import PROBES,REPO,edit
from prepare_boards1355 import single_load_epoch

OUT=PROBES/'nes-window1365'
PRIOR=PROBES/'nes-window1364'
BASE=PRIOR/'arm01'
M=PROBES/'nes-window1322/trial03/m4u'
N=PROBES/'nes-window1303/fit-nr0/inputs'
TREE='mn4'
NAME='nes-mn4.bi3'

def board(dst):
    b=dst/TREE
    shutil.copytree(M,b)
    assert (M/'sink-program.hex').read_bytes()==(N/'sink-program.hex').read_bytes()
    single_load_epoch(b,vrc_comment=False)
    total="(nrom ? (m4_small ? 20'h06000 : 20'h0a000) : (m4_small ? 20'h60000 : 20'h80000))"
    edit(b/'nes_source_epoch207.sv',('input wire m4_small,','input wire nrom,m4_small,'),
         ("(m4_small ? 20'h60000 : 20'h80000)",total),
         ('exactly256KiB PRG+128KiB CHR-ROM, including its32KiB\n // mirror mode.', 'fixed NROM or MMC3-family ROM geometry.'))
    edit(b/'nes_rom_spi.sv',
         ('output reg m4_small,','output reg nrom,m4_small,'),
         ("mt_bound ? (m4_small ?", "mt_bound ? (nrom ? 8'ha7 : m4_small ?"),("8'hbf;","8'he0;"),
         ('begin m4_small<=0;', 'begin nrom<=0;m4_small<=0;'),
         ('{vertical,m4_small,mt_small}<=pending_arg[4:2];',
          '{nrom,vertical,m4_small,mt_small}<={~pending_arg[6],pending_arg[6] ? pending_arg[4:2] : {pending_arg[3],pending_arg[2],1\'b0}};'),
         ("mt_bound || (arg & 8'he2)!=8'h42 || (arg[2] && |arg[4:3])",
          "mt_bound || ((arg & 8'hf2)!=8'h02 && ((arg & 8'he2)!=8'h42 || (arg[2] && |arg[4:3])))"))
    edit(b/'nes_spi_boot.sv',('output wire m4_small,','output wire nrom,m4_small,'),
         ('control(.vertical','control(.nrom(nrom),.vertical'),('.m4_small(m4_small),.check_enable','.m4_small(m4_small),.nrom(nrom),.check_enable'),
         ('content_lifetime(.','content_lifetime(.nrom(nrom),.'))
    # Precompute the boundary from the accepted geometry.  The last byte
    # has all 13 low address bits set in all four cartridge shapes.
    edit(b/'nes_rom_loader.sv',('input wire m4_small,','input wire nrom,m4_small,'),
         ("total=m4_small ? 20'h60000 : 20'h80000;",'total='+total+';'),
         ('writing_chr=loaded_bytes','writing_chr=nrom ? (m4_small ? loaded_bytes[14] : loaded_bytes[15]) : loaded_bytes'),
         ("byte_address={writing_chr,", "byte_address=nrom ? {writing_chr,6'd0,writing_chr ? 2'd0 : loaded_bytes[14:13],loaded_bytes[12:0]} : {writing_chr,"),
         ('loaded_bytes[19:17]<total[19:17]','!count_complete'),
         ("(&loaded_bytes[16:0]) && (loaded_bytes[19:17]=={2'b01,!m4_small})",
          "(&loaded_bytes[12:0]) && (nrom ? (m4_small ? loaded_bytes[14] : loaded_bytes[15]) : (&loaded_bytes[16:13] && loaded_bytes[19:17]=={2'b01,!m4_small}))"))
    edit(b/'nes_rom_boot.sv',('input wire m4_small,','input wire nrom,m4_small,'),
         ('loader(.m4_small','loader(.nrom(nrom),.m4_small'),
         ('wire address_valid=!check_address',"""wire address_valid=nrom ?
   (~|check_address[19:16] && (m4_small ? (!check_address[15] && !(&check_address[14:13])) :
       (!check_address[15] || !(|check_address[14:13])))) : !check_address"""),
         ('wire check_chr=check_address','wire check_chr=nrom ? (m4_small ? check_address[14] : check_address[15]) : check_address'),
         ("physical_check_address={check_chr,3'b000,\n     check_address[17]^(check_chr && m4_small),check_address[16:0]};","""physical_check_address={check_chr,3'd0,
     !nrom && (check_address[17]^(check_chr && m4_small)),
     !nrom && check_address[16], !nrom && check_address[15],
     check_address[14] && !(nrom && m4_small),check_address[13:0]};
 // Both NROM PRG sizes are 8 KiB aligned. A13 is always zero in the CHR window.
 // A14 is the short PRG/CHR split and A15 is the long one."""),
         ("check_response_address={1'b0,raw_check_address","check_response_address=nrom ? (raw_check_address[21] ? {4'b0,!m4_small,m4_small,1'b0,raw_check_address[12:0]} : {5'b0,raw_check_address[14:0]}) : {1'b0,raw_check_address"))
    edit(b/'nes_live_joint.sv',('wire vertical_mem;',"""wire nrom_mem,vertical_mem;
 (* preserve *) reg nrom_meta,nrom;
 always @(posedge clk)begin nrom_meta<=nrom_mem;nrom<=nrom_meta;end"""),
         ('loader_boot(.vertical','loader_boot(.nrom(nrom_mem),.vertical'),
         ('native_frame(.vertical(vertical),.m4_small(m4_small)','native_frame(.vertical(vertical && !nrom),.m4_small(m4_small && !nrom)'))
    sdc=b/'board.sdc'
    lines=[line.replace(b'|vertical',b'|nrom') for line in sdc.read_bytes().splitlines() if b'|vertical_meta}' in line]
    assert len(lines)==2
    with sdc.open('ab') as f:f.write(b'\n'+b'\n'.join(lines)+b'\n')
    edit(b/'nes_probe.sv',('input wire m4_small,','input wire nrom,m4_small,'),
         ("mt_small ? 64'd118","nrom ? {43'd0,1'b1,3'd0,vertical,m4_small,11'd0,4'd4} : mt_small ? 64'd118"))
    # Use bits 20,16,15 solely at the wrapper. Never activate extra MMC3 subtypes.
    edit(b/'cart_nrom.sv',('wire [18:0] game148_chr_offset;',"""wire fixed_rom=flags[20];

wire [18:0] game148_chr_offset;"""),
         ("game148_hint_physical=22'h200000","game148_hint_physical=fixed_rom ? {9'h100,game148_hint_logic[12:0]} : 22'h200000"),
         ('wire [15:0] ignored_audio', """wire nt=fixed_rom ? (flags[16] ? chr_ain_orig[10] : chr_ain_orig[11]) : va;
wire [15:0] ignored_audio"""),
         ('.enable(!reset),.flags(flags[31:0])',".enable(!reset && !fixed_rom),.flags({17'd0,flags[14:0]})"),
         (': prg_ain[15] ?',": fixed_rom ? {10'd0,prg_ain[14] & ~flags[15],prg_ain[13:0]} : prg_ain[15] ?"),
         ('prg_dout = pd;', "prg_dout = fixed_rom ? 8'hff : pd;"),
         ("1'b1 : pa;", "1'b1 : fixed_rom ? (prg_ain[15] && !prg_write) : pa;"),
         ('= ignored_flags[3];','= fixed_rom || ignored_flags[3];'),
         ("chr_aout = vc ? (22'h3a0000|{11'd0,va,chr_ain_orig[9:0]}) :",
          "chr_aout = vram_ce ? (22'h3a0000|{11'd0,nt,chr_ain_orig[9:0]}) : fixed_rom ? {9'h100,chr_ain_orig[12:0]} :"),
         ('chr_allow = ca;', 'chr_allow = !fixed_rom && ca;'),('vram_a10 = va;', 'vram_a10 = nt;'),
         ('vram_ce = vc;', 'vram_ce = fixed_rom ? chr_ain_orig[13] : vc;'),('irq = mi;', 'irq = !fixed_rom && mi;'))
    edit(b/'rtl/ppu.sv',('output wire sprite_preview699,','output wire bg_pattern_read,sprite_preview699,'),
         ('assign sprite_preview699=',"""assign bg_pattern_read=is_rendering_d && !sprite_load_en &&
    read_2007_delayed==0 && write_2007_delayed==0;
assign sprite_preview699="""))
    edit(b/'rtl/nes.v',('wire sprite_wait,sprite_preview699;', 'wire sprite_wait,sprite_preview699,bg_pattern_read;'),
         ('.sprite_preview699(sprite_preview699),','.bg_pattern_read(bg_pattern_read),.sprite_preview699(sprite_preview699),'),
         ('(mapper_flags[14] || !prg_mask[17] || (sprite_preview699 && !cycle[0]))',
          '(mapper_flags[20] ? ((sprite_preview699 || bg_pattern_read) && !cycle[0]) : (mapper_flags[14] || !prg_mask[17] || (sprite_preview699 && !cycle[0])))'))

    edit(b/'nes_live_joint.sv',('rom_service(.m4_small','rom_service(.nrom(nrom),.m4_small'))
    edit(b/'nes_rom_service.sv',('input wire m4_small,','input wire nrom,m4_small,'),
         ("cpumem_addr<(m4_small ?", "cpumem_addr<(nrom ? 25'h08000 : m4_small ?"),
         ("<22'h240000", "<(nrom ? 22'h202000 : 22'h240000)",2))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        path=s/'nes_menu_diagnostic.c'
        table=next(l for l in path.read_text().splitlines() if l.startswith('static const unsigned char path_offset'))
        values=list(map(int,table.split('{')[1].split('}')[0].split(',')))
        assert {i+0x7c for i,v in enumerate(values) if v in (85,107)}=={0x97,0x98,0x9e,0xa7}
        offsets=','.join(str(85 if n==107 else n-4 if n>107 else n) for n in values)
        edit(path,(r'm4u\000',r'mn4\000'),(r'nr0\000',''),(table,table.split('{')[0]+'{'+offsets+'};'))
        edit(s/'nes_run136.inc',('=0xbf','=0xe0',3),('[0xa6-0x94]', '[0xa7-0x94]=0xe0,[0xa6-0x94]'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1364')
                    data=data.replace(prefix+b'1364',prefix+b'1365')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    {'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
