# SPDX-License-Identifier: MIT
"""Join the wide MMC5 window with both MMC5 ROM configurations."""
import sys,shutil
from prepare_boards1311 import PROBES,REPO,edit
from prepare_boards1355 import single_load_epoch
from prepare_boards1356 import predecode_offset

OUT=PROBES/'nes-window1359'
PRIOR=PROBES/'nes-window1357'
BASE=PRIOR/'arm01'
M=PROBES/'nes-window1345/trial01/fit/inputs'
E=PROBES/'nes-cart1097/fit01/inputs'
TREE='x5u'
NAME='nes-x5u.bi3'
MODES={'ex5w':2,'ex5h':6,'m5p':66,'m5g':70}


def board(dst):
    b=dst/TREE
    shutil.copytree(M,b)
    epoch=b/'nes_source_epoch207.sv'
    edit(epoch,('gray;reg exhausted,at_limit;','gray;reg exhausted;'),
         ('exhausted<=0;at_limit<=0;','exhausted<=0;'),
         ("if(at_limit)exhausted<=1;\n   else begin serial<=next_serial;at_limit<=serial==32'hfffffffe;end",
          "if(serial==32'hffffffff)exhausted<=1;\n   else begin serial<=next_serial;end"))
    single_load_epoch(b)
    predecode_offset(b)
    edit(b/'nes_rom_spi.sv',('output reg mz_small,','output reg mz_ext,mz_small,'),
         ("(mz_small ? 8'h9c : 8'hb7) : 8'hd3","(mz_ext ? 8'h90 : mz_small ? 8'h9c : 8'hb7) : 8'hdc"),
         ('begin mz_small<=0;','begin mz_ext<=0;mz_small<=0;'),
         ('mz_small<=pending_arg[2];','{mz_ext,mz_small}<={~pending_arg[6],pending_arg[2]};'),
         ("(arg & 8'hfa)!=8'h42","(arg & 8'hba)!=8'h02"))
    edit(b/'nes_spi_boot.sv',('output wire mz_small,','output wire mz_ext,mz_small,'),
         ('control(.mz_small','control(.mz_ext(mz_ext),.mz_small'),
         ('(.short_prg','(.mz_ext(mz_ext),.short_prg',2))
    edit(b/'nes_live_joint.sv',('wire mz_mem;','wire ext_mem,mz_mem;'),
         ('reg mz_meta,mz_small;','reg ext_meta,mz_ext,mz_meta,mz_small;'),
         ('mz_small<=mz_meta;','mz_small<=mz_meta;ext_meta<=ext_mem;mz_ext<=ext_meta;'),
         ('loader_boot(.mz_small','loader_boot(.mz_ext(ext_mem),.mz_small'),
         ('native_frame(.snapshot_conflict','native_frame(.mz_ext(mz_ext),.snapshot_conflict'),
         ('rom_service(.native_core_safe','rom_service(.mz_ext(mz_ext),.native_core_safe'),
         ('.cpumem_addr(cpumem_addr),.cpumem_read', '.cpumem_addr({cpumem_addr[24:20],cpumem_addr[19] && !(mz_ext && mz_small),cpumem_addr[18:0]}),.cpumem_read'))
    path=b/'board.sdc'
    sync=[l.replace('|mz_small}','|mz_ext}').replace('|mz_meta}','|ext_meta}') for l in path.read_text().splitlines() if '|mz_meta}' in l]
    assert len(sync)==2
    with path.open('a') as f:f.write('\n'+'\n'.join(sync)+'\n')
    total="short_prg ? 22'h060000 : 22'h100000"
    size="mz_ext ? (short_prg ? 22'h180000 : 22'h200000) : "+total
    edit(epoch,('input wire short_prg','input wire mz_ext,short_prg'),(total,size),
         ('This loader accepts 128 or 256 KiB PRG plus 128 KiB CHR-ROM.','Only the exact byte count for the bound MMC5 mode can be admitted.'))
    for part,index in [('loader','loaded_bytes'),('boot','check_address')]:
        edit(b/f'nes_rom_{part}.sv',('input wire short_prg','input wire mz_ext,short_prg'),
             ('pattern=short_prg',f'pattern=mz_ext ? ({index}[20] || (short_prg && {index}[19])) : short_prg'),
             ("pattern,2'b00,!short_prg &&",f"pattern,1'b0,mz_ext && ({index}[19] ^ (short_prg && pattern)),(mz_ext || !short_prg) &&"))
    edit(b/'nes_rom_loader.sv',(total,size),
         ("loaded_bytes[20:8]==(short_prg ? 13'h05ff : 13'h0fff)",
          "&loaded_bytes[16:8] && loaded_bytes[20:17]==(mz_ext ? (short_prg ? 4'hb : 4'hf) : (short_prg ? 4'h2 : 4'h7))"))
    edit(b/'nes_rom_boot.sv',('loader(.check_loaded','loader(.mz_ext(mz_ext),.check_loaded'),
         ("short_prg ? check_address<22'h060000 : check_address<22'h100000",f"check_address<({size})"),
         ('check_response_address=short_prg',"check_response_address=mz_ext ? {1'b0,raw_check_address[21] && (!short_prg || raw_check_address[19]),raw_check_address[19]^(short_prg && raw_check_address[21]),raw_check_address[18:0]} : short_prg"))
    edit(b/'nes_probe.sv',('input wire mz_small','input wire mz_ext,mz_small'),
         ("{2'b00,!mz_small,18'h3ffff}","{1'b0,mz_ext,mz_ext || !mz_small,18'h3ffff}"),
         ("{1'b0,{2{!mz_small}},17'h1ffff}","{mz_ext,{2{mz_ext || !mz_small}},17'h1ffff}"))
    edit(b/'cart_nrom.sv',('ex=nt &&','ex=!chr_mask[19] && nt &&'),
         ('attr_sel || (nt && source[1])','attr_sel || (!chr_mask[19] && nt && source[1])'),
         ('vram_ce=nt && !source[1];','vram_ce=nt && (!source[1] || chr_mask[19]);'),
         ("{6'd0,prg[18]&prg_mask[18]","{5'd0,prg[19]&prg_mask[19],prg[18]&prg_mask[18]"),
         ('chr[18:0]&chr_mask[18:0]','chr&chr_mask'),('prediction[18:0]&chr_mask[18:0]','prediction&chr_mask'),
         ('cartridge(.state_write','cartridge(.mz_ext(chr_mask[19]),.state_write'),
         ('module nes_exrom1056(','module nes_exrom1056(input wire mz_ext,'),
         ('fill_tile<=reg_data;', "fill_tile<=mz_ext ? 8'd0 : reg_data;"),
         ('fill_color<=reg_data[1:0];',"fill_color<=mz_ext ? 2'd0 : reg_data[1:0];"))
    edit(b/'rtl/nes.v',('exram_turn <= cart_ce','exram_turn <= !chr_mask[19] && cart_ce'),
         ('(bg_room || (scanline_ppu>=242','(!chr_mask[19] || !div_cpu[2]) && ((!chr_mask[19] && bg_room) || (scanline_ppu>=242'),
         ('cpu_addr[15] || cpu_addr[15:13]==0','cpu_addr[15] || (!chr_mask[19] && cpu_addr[15:13]==0)'))
    edit(b/'nes_rom_service.sv',('output wire native_core_safe','input wire mz_ext,output wire native_core_safe'),
         ('|| (cpumem_addr[21] && !cpumem_addr[18])','|| (!mz_ext && cpumem_addr[21] && !cpumem_addr[18])'))
    for part in ('capture','frame'):
        edit(b/f'nes_native_{part}201.sv',('input wire snapshot_conflict','input wire mz_ext,snapshot_conflict'))
    edit(b/'nes_native_frame201.sv',('compact(','compact(.mz_ext(mz_ext),'))
    edit(b/'nes_native_compact181.sv',('module nes_native_compact181(','module nes_native_compact181(input wire mz_ext,'),
         ('reg [2:0] row_fine;','reg [2:0] row_fine,last_fine;'),
         ('pixel_split=checked_uniform_split','pixel_split=!mz_ext && checked_uniform_split'),
         ('changed=different || !previous_valid;', "changed=different || !previous_valid || (mz_ext && (row_fine==0 || row_fine!=last_fine+3'd1));"),
         ('previous_valid<=!row_patched','last_fine<=row_fine;previous_valid<=!row_patched'))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        path=s/'nes_menu_diagnostic.c'
        table=next(l for l in path.read_text().splitlines() if l.startswith('static const unsigned char path_offset'))
        values=list(map(int,table.split('{')[1].split('}')[0].split(',')))
        assert {i+0x7c for i,v in enumerate(values) if v in (63,106)}=={0x90,0x9c,0xb7}
        offsets=','.join(str(63 if n==106 else n-5 if n>106 else n-1 if n>63 else n) for n in values)
        edit(path,(r'ex5w\000',r'x5u\000'),(r'm5r\000',''),(table,table.split('{')[0]+'{'+offsets+'};'))
        edit(s/'nes_run136.inc',('unsigned initial=(nes_board_id==0x83','unsigned initial=nes_board_id==0x90 ? 0xdc : (nes_board_id==0x83'),
             ('[0x9c-0x94]=0xd3,[0xb7-0x94]=0xd3','[0x9c-0x94]=0xdc,[0xb7-0x94]=0xdc'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1357')
                    data=data.replace(prefix+b'1357',prefix+b'1359')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':{'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
