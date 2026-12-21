# SPDX-License-Identifier: MIT
"""Consolidate the five standard MMC3 geometries, retaining save IDs."""
import sys,shutil
from prepare_boards1311 import PROBES,REPO,edit
from prepare_boards1355 import single_load_epoch
from cross_boards1356 import OUT,BASE,E,M

PRIOR=BASE.parent
TREE='mcu'
NAME='nes-mcu.bi3'
# BEGIN bit 4 selects 2:1 PRG/CHR, bit 3 selects horizontal for equal
# sizes only and bit 2 selects the smaller geometry within either pair.
MODES={'tf':66,'m4tv':70,'m4sh':74,'chrrom':82,'m4-32':86}


def board(dst):
    b=dst/TREE
    shutil.copytree(E,b)
    # Keep the independent left mask sink and the delayed checked launch.
    # Use initialized PPU RAM across all profiles.
    edit(b/'rtl/ppu.sv',('.power_up_uninitialized("TRUE")','.power_up_uninitialized("FALSE")',6))
    edit(b/'rtl/nes.v',('bg_pattern_read && !ppumem_addr[17]','bg_pattern_read && !prg_mask[17] && !ppumem_addr[17]'))
    edit(b/'nes_probe.sv',('input wire tv_horizontal,tv_small','input wire wide,tv_horizontal,tv_small'),
         ('~tv_horizontal,14', '(wide ? tv_small : ~tv_horizontal),14'),
         ("tv_small ? 21'h00ffff : 21'h01ffff","{2'b0,wide && !tv_small,wide,wide || !tv_small,16'hffff}"),
         ("tv_small ? 20'h0ffff : 20'h1ffff","{2'b0,wide && !tv_small,wide || !tv_small,16'hffff}"))
    # Store the full CPU tag for Kirby. The mapper masks both CHR ports.
    shutil.copyfile(M/'nes_rom_service.sv',b/'nes_rom_service.sv')
    edit(b/'nes_rom_service.sv',('input wire mc_small,','input wire wide,tv_small,'),
         ("(mc_small ? 25'h40000 : 25'h80000)","(wide ? (tv_small ? 25'h40000 : 25'h80000) : (tv_small ? 25'h10000 : 25'h20000))"),
         ("(mc_small ? 22'h220000 : 22'h240000)","(wide && !tv_small ? 22'h240000 : !wide && tv_small ? 22'h210000 : 22'h220000)",2))
    edit(b/'nes_live_joint.sv',('wire tv_mem,tv_h_mem;','wire wide_mem,tv_mem,tv_h_mem;'),
         ('reg tv_meta,','reg wide_meta,wide,tv_meta,'),
         ('begin tv_h_meta','begin wide_meta<=wide_mem;wide<=wide_meta;tv_h_meta'),
         ('loader_boot(.tv_horizontal','loader_boot(.wide(wide_mem),.tv_horizontal'),
         ('rom_service(.tv_small','rom_service(.wide(wide),.tv_small'))
    path=b/'board.sdc'
    lines=[l for l in path.read_bytes().splitlines(True) if b'|tv_small}' in l]
    assert len(lines)==2
    path.write_bytes(path.read_bytes()+b''.join(l.replace(b'|tv_small}',b'|wide}').replace(b'|tv_meta}',b'|wide_meta}') for l in lines))
    edit(b/'nes_spi_boot.sv',('output wire tv_horizontal','output wire wide,tv_horizontal'),
         ('.tv_small(tv_small)', '.wide(wide),.tv_small(tv_small)',3))
    total="{wide && !tv_small,wide || !tv_small,tv_small,17'd0}"
    edit(b/'nes_rom_spi.sv',('output reg tv_horizontal','output reg wide,tv_horizontal'),
         ("(tv_horizontal ? 8'h96 : 8'h89) : 8'hca", "(wide ? (tv_small ? 8'h8b : 8'h7c) : tv_horizontal ? 8'h96 : 8'h89) : 8'hda"),
         ('begin tv_horizontal<=0','begin wide<=0;tv_horizontal<=0'),
         ('{tv_horizontal,tv_small}<=pending_arg[3:2]','{wide,tv_horizontal,tv_small}<=pending_arg[4:2]'),
         ("(arg & 8'hf2)!=8'h42 || &arg[3:2]","(arg & 8'he2)!=8'h42 || (arg[3] && (arg[4] || arg[2]))"))
    predecode_offset(b)
    edit(b/'nes_source_epoch207.sv',('input wire tv_small,','input wire wide,tv_small,'),
         ("(tv_small ? 20'h20000 : 20'h40000)",total))
    single_load_epoch(b)
    edit(b/'nes_source_epoch207.sv',
         ('This loader accepts 128 or 256 KiB PRG plus 128 KiB CHR-ROM.',
          'BEGIN selects the combined PRG and CHR-ROM byte count.'))
    def pattern(a):
        return f"(wide ? (tv_small ? {a}[18] : {a}[19]) : (tv_small ? {a}[16] : {a}[17]))"
    def physical(a,chr_bit):
        return "{"+chr_bit+",2'b0,wide && !tv_small && "+a+"[18],wide && "+a+"[17],(wide || !tv_small) && "+a+"[16],"+a+"[15:0]}"
    edit(b/'nes_rom_loader.sv',('input wire tv_small,','input wire wide,tv_small,'),
         ("tv_small ? 20'h20000 : 20'h40000",total),
         ('tv_small ? loaded_bytes[16] : loaded_bytes[17]',pattern('loaded_bytes')),
         ("{writing_chr,4'd0,loaded_bytes[16] & ~tv_small,loaded_bytes[15:0]}",physical('loaded_bytes','writing_chr')),
         ('loaded_bytes<total','!count_complete'),
         ("loaded_bytes==(tv_small ? 20'h1ffff : 20'h3ffff)","(&loaded_bytes[16:0]) && loaded_bytes[19:17]==(wide ? (tv_small ? 3'd2 : 3'd5) : {2'b0,!tv_small})"))
    edit(b/'nes_rom_boot.sv',('input wire tv_small,','input wire wide,tv_small,'),
         ('nes_rom_loader loader(.tv_small(tv_small)', 'nes_rom_loader loader(.wide(wide),.tv_small(tv_small)'),
         ('~|check_address[19:18] && !(tv_small && check_address[17])','check_address<'+total),
         ("""(tv_small ? check_address[16] : check_address[17]) ?
     (22'h200000 | {check_address[16] & ~tv_small,check_address[15:0]}) : {2'b0,check_address}""",physical('check_address',pattern('check_address'))),
         ("{2'b0,raw_check_address[21] & ~tv_small,tv_small ? raw_check_address[21] : raw_check_address[16],raw_check_address[15:0]}",
          """{wide && !tv_small && raw_check_address[21],
   wide && (tv_small ? raw_check_address[21] : raw_check_address[18]),
   wide ? raw_check_address[17] : !tv_small && raw_check_address[21],
   !wide && tv_small ? raw_check_address[21] : raw_check_address[16],raw_check_address[15:0]}"""))


def predecode_offset(b):
    # Capture byte enables one bit early. A complete packet always has
    # four more bytes after the offset, so the zero check settles before SS.
    edit(b/'nes_rom_spi.sv',
         ('reg [23:0] offset;',"""reg [23:0] offset;
 reg [2:0] offset_write;
 reg offset_nonzero;
 always @(posedge mem_clk or posedge reset)begin
  if(reset)offset_write<=0;
  else if(ss_sync[1])offset_write<=0;
  else if(sck_sync[1] && !sck_previous)
   offset_write<={bit_count==6 && byte_count==1,bit_count==6 && byte_count==2,bit_count==6 && byte_count==3};
 end
 always @(posedge mem_clk)offset_nonzero<=|offset;"""),
         ('offset!=0','offset_nonzero',2),
         ('    shift<=incoming;',"""    if(offset_write[2])offset[23:16]<=incoming;
    if(offset_write[1])offset[15:8]<=incoming;
    if(offset_write[0])offset[7:0]<=incoming;
    shift<=incoming;"""),
         ('      1:offset[23:16]<=incoming;2:offset[15:8]<=incoming;3:offset[7:0]<=incoming;', ''))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        path=s/'nes_menu_diagnostic.c'
        table=next(l for l in path.read_text().splitlines() if l.startswith('static const unsigned char path_offset'))
        values=list(map(int,table.split('{')[1].split('}')[0].split(',')))
        assert {i+0x7c for i,v in enumerate(values) if v in (0,46)}=={0x7c,0x8b,0x89,0x96}
        offsets=','.join(str(0 if n==46 else n-5 if n>46 else n) for n in values)
        edit(path,(r'mc3\000',r'mcu\000'),(r'm4eq\000',''),(table,table.split('{')[0]+'{'+offsets+'};'))
        edit(s/'nes_mmc479.h',('[0x7c-0x7c]=64','[0x7c-0x7c]=80'),('[0x8b-0x7c]=68','[0x8b-0x7c]=84'))
        edit(s/'nes_run136.inc',('? 0xd4 :','? 0xda :'),('? 0xca :','? 0xda :'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1355')
                    data=data.replace(prefix+b'1355',prefix+b'1356')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':{'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
