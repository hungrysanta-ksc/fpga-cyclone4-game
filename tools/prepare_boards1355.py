# SPDX-License-Identifier: MIT
"""Share VRC4 (21) and VRC2a (22), preserving both checkpoint layouts."""
import sys,shutil
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1355'
PRIOR=PROBES/'nes-window1354'
BASE=PRIOR/'arm02'
LARGE=PROBES/'nes-cart1092/route-m21/inputs'
SMALL=PROBES/'nes-cart1118/fit-vrc2a/inputs'
TREE='v2u'
NAME='nes-v2u.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(SMALL,b)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'ha1,", "snapshot<={8'h83,",2))
    bind_geometry(b,'vrc','d9','83','a1')
    # Same 128 KiB CHR in both variants. Only PRG bit 17 and CHR base differ.
    total="{1'b0,1'b1,!vrc_small,17'd0}"
    edit(b/'nes_rom_spi.sv',('check_next<loaded_bytes',"!check_next[19] && !(check_next[18] && (vrc_small || check_next[17]))"),
         ('check_next==loaded_bytes','check_next=='+total))
    edit(b/'nes_source_epoch207.sv',('module nes_source_epoch207(', 'module nes_source_epoch207(input wire vrc_small,'),
         ("loaded_bytes!=20'h40000","loaded_bytes!="+total))
    edit(b/'nes_rom_boot.sv',('module nes_rom_boot(', 'module nes_rom_boot(input wire vrc_small,'),
         ('loader(.check_loaded','loader(.vrc_small(vrc_small),.check_loaded'),
         ("check_address < 20'h40000","!check_address[19] && !(check_address[18] && (vrc_small || check_address[17]))"),
         ("check_address[17] ?\n     (22'h200000 | check_address[16:0]) : {2'b0,check_address}",
          "{vrc_small ? check_address[17] : check_address[18],3'b0,!vrc_small && check_address[17],check_address[16:0]}"),
         ("(raw_check_address[21] ? 20'h20000 : 20'd0) | raw_check_address[16:0]",
          "{1'b0,!vrc_small && raw_check_address[21],vrc_small ? raw_check_address[21] : raw_check_address[17],raw_check_address[16:0]}"))
    edit(b/'nes_rom_loader.sv',('input wire load_begin,','input wire vrc_small,load_begin,'),
         ("total=20'h40000;",'total='+total+';'),('loaded_bytes<total','!count_complete'),
         ("wire [21:0] byte_address=loaded_bytes[17]?22'h200000+{5'd0,loaded_bytes[16:0]}:{2'd0,loaded_bytes};",
          """wire chr_region=vrc_small ? loaded_bytes[17] : loaded_bytes[18];
 wire [21:0] byte_address={chr_region,3'b0,!vrc_small && loaded_bytes[17],loaded_bytes[16:0]};"""),
         ('loaded_bytes[17]?byte_address','chr_region?byte_address',3),
         ("loaded_bytes==total-1'b1","(&loaded_bytes[16:0]) && chr_region"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire vrc_small,'),
         ("cpumem_addr<25'h20000","cpumem_addr<25'h40000 && !(vrc_small && cpumem_addr[17])"))
    edit(b/'nes_probe.sv',('input wire cart_ppu_ready,','input wire vrc_small,cart_ppu_ready,'),
         ("64'd4)","{49'd0,vrc_small,14'd4})"),("21'h01ffff","{3'd0,!vrc_small,17'h1ffff}"))
    # Preserve the original M21 sprite preview and raster change notification.
    edit(b/'rtl/nes.v',
         ('wire sprite_wait,sprite_preview699;','wire vrc2=mapper_flags[14];\nwire sprite_wait,sprite_preview699;'),
         ('eligible(wait_eligible || cpu_window)','eligible(vrc2 && (wait_eligible || cpu_window))'),
         ('&& !(sprite_preview699 || sprite_high703)','&& (!vrc2 || !(sprite_preview699 || sprite_high703))'),
         ('assign ppumem_addr  = chr_linaddr;', 'assign ppumem_addr  = (!vrc2 && sprite_preview699) ? mapper_preview703 : chr_linaddr;'),
         ("{chr_linaddr[21:4],1'b1,chr_linaddr[2:0]}","{vrc2 ? chr_linaddr[21:4] : mapper_preview703[21:4],1'b1,chr_linaddr[2:0]}"),
         ("(prg_addr[15:13]==3'b100 || prg_addr[15:13]==3'b101);",
          "(vrc2 ? (prg_addr[15:14]==2'b10) : (prg_addr[15:12]==9 || (prg_addr[15:12]>=11 && prg_addr[15:12]<=14)));"))
    old=(LARGE/'cart_nrom.sv').read_text()
    irq=old[old.index('         15:case'):old.index('       endcase\n     end\n   end')]
    edit(b/'cart_nrom.sv',
         ('cartridge(.state_write','cartridge(.vrc2(flags[14]),.state_write'),
         ('input wire state_write,','input wire vrc2,state_write,'),
         ("wire work_ram=1'b0","wire work_ram=!flags[14]"),
         ('if(reset)latch<=0;', 'if(reset || !flags[14])latch<=0;'),
         ('assign prg_bus_write=prg_ain','assign prg_bus_write=flags[14] && prg_ain'),
         ('wire a0=cpu[1], a1=cpu[0];','wire a0=cpu[1] | (!vrc2 && cpu[6]), a1=vrc2 ? cpu[0] : cpu[2]|cpu[7];'),
         ('{data[3:0],patterns[index]', '{vrc2 && data[3],data[2:0],patterns[index]'),
         ('mirror<=1;', 'mirror<={1\'b0,vrc2};'),
         ('patterns[i]<=state_word[8*i +: 8];','patterns[i]<={vrc2 && state_word[8*i+7],state_word[8*i +: 7]};'),
         ("9: mirror<={1'b0,data[0]};","9: if(!vrc2 && a1)swap<=data[1];else mirror<={!vrc2 && data[1],data[0]};"),
         ('patterns[index]<=next_pattern;', 'patterns[index]<=next_pattern;\n'+irq.strip('\n').replace('15:case','15:if(!vrc2)case')),
         ('(cpu[14]) ? 30','(cpu[14] ^ (swap && !vrc2)) ? 30'),
         ("{3'd0,bank[3:0]", "{2'd0,!vrc2 && bank[4],bank[3:0]"),
         ('patterns[ppu[12:10]][7:1]', 'vrc2 ? patterns[ppu[12:10]][7:1] : patterns[ppu[12:10]][6:0]'),
         ('predicted[7:1]', 'vrc2 ? predicted[7:1] : predicted[6:0]'),
         ("assign irq=1'b0;", "assign irq=!vrc2 && pending;"))


    # MAPRAM owns the register port during the stopped checkpoint. Both
    # live PPU ports remain independent of the savestate address.
    edit(b/'cart_nrom.sv',
         ('.vrc2(flags[14])','.vrc2(flags[14]),.checkpoint(Savestate_MAPRAMactive)'),
         ('input wire vrc2,state_write,','input wire vrc2,checkpoint,state_write,'),
         ('wire [7:0] next_pattern=',"""wire [7:0] shared_pattern=patterns[checkpoint ? state_lane : index];
   wire [7:0] next_pattern="""),
         ('patterns[index][3:0]','shared_pattern[3:0]'),
         ('patterns[index][7:4]','shared_pattern[7:4]'),
         (' : patterns[state_lane];',' : shared_pattern;'),
         ("prescaler<=prescaler<=3 ? prescaler+9'd338 : prescaler-9'd3;",
          "prescaler<=prescaler + ((prescaler<=3) ? 9'd338 : 9'd509);"))


    single_load_epoch(b)


def single_load_epoch(b, *, vrc_comment=True):
    # This image rejects every subsequent BEGIN, including after STOP.
    # Only epochs 0 and 1 are reachable. A second pulse inside the board
    # permanently closes admission until the same cold reset as vrc_bound.
    edit(b/'nes_source_epoch207.sv',
         ("reg [31:0] serial,gray;reg exhausted;\n wire [31:0] next_serial=serial+32'd1;",
          "reg serial,gray,exhausted;"),
         ("if(serial==32'hffffffff)exhausted<=1;\n   else begin serial<=next_serial;end",
          "if(serial)exhausted<=1;\n   serial<=1;"),
         ("gray<=serial^(serial>>1);","gray<=serial;"),
         ("reg [31:0] epoch_meta,epoch_sync;", "reg epoch_meta,epoch_sync;"),
         ("reg [31:0] previous;", "reg previous;"),
         ("admitted<=epoch_sync==previous;", "admitted<=epoch_sync && previous;"),
         ("assign live_epoch=epoch_sync;", "assign live_epoch={31'd0,epoch_sync};"))
    if vrc_comment:
        edit(b/'nes_source_epoch207.sv',
         ("// This loader accepts exactly256KiB PRG+128KiB CHR-ROM, including its32KiB\n // mirror mode.",
          "// This loader accepts 128 or 256 KiB PRG plus 128 KiB CHR-ROM."))
    # Replace exactly 32 named Gray crossings by the remaining one.
    # Keep the original setup limits and first synchronizer hold exception.
    for file in ('initial576.sdc','cdc576.sdc'):
        path=b/file
        lines=path.read_bytes().splitlines(keepends=True)
        pins=[l for l in lines if b'content_lifetime|gray[' in l]
        assert len(pins)==64 and all(b'|epoch_meta[' in l for l in pins)
        path.write_bytes(b''.join(l.replace(b'|gray[0]',b'|gray').replace(b'|epoch_meta[0]',b'|epoch_meta')
                         for l in lines if l not in pins or b'|gray[0]' in l))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        path=s/'nes_menu_diagnostic.c'
        table=next(l for l in path.read_text().splitlines() if l.startswith('static const unsigned char path_offset'))
        values=list(map(int,table.split('{')[1].split('}')[0].split(',')))
        assert values[0x83-0x7c]==27 and values[0xa1-0x7c]==115
        offsets=','.join(str(27 if n==115 else n-6 if n>115 else n) for n in values)
        edit(path,(r'm21\000',r'v2u\000'),(r'vrc2a\000',''),(table,table.split('{')[0]+'{'+offsets+'};'))
        edit(s/'nes_mmc479.h',('[0xab-0x7c]=64','[0xab-0x7c]=64,[0x83-0x7c]=64,[0xa1-0x7c]=68'))
        edit(s/'nes_run136.inc',('unsigned initial=nes_board_id==0x88','unsigned initial=(nes_board_id==0x83 || nes_board_id==0xa1) ? 0xd9 : nes_board_id==0x88'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1354')
                    data=data.replace(prefix+b'1354',prefix+b'1355')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':{'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
