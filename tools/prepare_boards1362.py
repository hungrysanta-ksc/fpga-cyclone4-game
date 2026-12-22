# SPDX-License-Identifier: MIT
"""Combine VRC4 wiring modes with the A3-selected VRC7b, preserving both slot layouts."""
from prepare_boards1311 import PROBES, REPO, edit
from prepare_boards1355 import single_load_epoch
from prepare_boards1349 import MODES as V4
import shutil,sys

OUT=PROBES/'nes-window1362'
PRIOR=PROBES/'nes-window1361'
BASE=PRIOR/'arm01'
FOUR=PROBES/'nes-window1350/trial07/v4r'
SEVEN=PROBES/'nes-cart1150/fit-vrc7b/inputs'
TREE='v47'
NAME='nes-v47.bi3'
BEGIN={**{k:m.geometry+2 for k,m in V4.items()},'vrc7b':82}

def board(dst):
    b=dst/TREE
    shutil.copytree(FOUR,b)
    assert (b/'sink-program.hex').read_bytes()==(SEVEN/'sink-program.hex').read_bytes()
    single_load_epoch(b)
    edit(b/'nes_source_epoch207.sv',('128 or 256 KiB PRG plus 128 KiB CHR-ROM','equal 128 or 256 KiB PRG and CHR-ROM'))
    edit(b/'nes_rom_spi.sv',('output reg vrc_narrow','output reg vrc7,vrc_narrow'),
         ("vrc_id=vrc_bound ? (vrc_narrow","vrc_id=vrc_bound ? vrc7 ? 8'hb4 : (vrc_narrow"),
         ("8'hd6;","8'hde;"),('vrc_narrow<=0','vrc7<=0;vrc_narrow<=0'),
         ('{vrc_narrow,vrc_small}<=pending_arg[3:2]','{vrc7,vrc_narrow,vrc_small}<=pending_arg[4:2]'),
         ("(arg & 8'hf2)!=8'h42","(arg & 8'he2)!=8'h42 || (arg[4] && |arg[3:2])"))
    # Snapshot the byte on the same edge as the ID and length. Load it
    # into the shifter on the first ID shift, before it can reach MISO.
    edit(b/'nes_rom_spi.sv',
         (' reg [55:0] snapshot;',""" reg [55:0] snapshot;
 reg [8:0] saved_flags;
 wire [7:0] status_byte={saved_flags[8:4],saved_flags[3:2] & {2{!saved_flags[4]}},
                         saved_flags[6] ? saved_flags[1] : saved_flags[0] && !saved_flags[4]};"""),
         ("""wire [7:0] flags={verified,check_done,check_enable,boot_fault,fault,run_enable&&!fault,loaded&&!fault,
                   check_enable?check_busy:(load_ready&&!fault)};""",
          """// Apply fault masking only after sampling every flag on the command edge.
 wire [8:0] flags={verified,check_done,check_enable,boot_fault,fault,run_enable,loaded,check_busy,load_ready};"""),
         ('vrc_id,flags,', "vrc_id,8'd0,",2),
         ("if(sck_sync[1] && !sck_previous)snapshot<={snapshot[54:0],1'b0};","""if(command_first_byte)saved_flags<=flags;
   if(sck_sync[1] && !sck_previous)begin
     snapshot<={snapshot[54:0],1'b0};
     if(byte_count==1 && bit_count==0)snapshot[48:41]<=status_byte;
   end"""))
    edit(b/'nes_spi_boot.sv',('output wire vrc_narrow','output wire vrc7,vrc_narrow'),
         ('control(.vrc_narrow','control(.vrc7(vrc7),.vrc_narrow'))
    edit(b/'nes_live_joint.sv',('wire vrc_mem,','wire seven_mem,vrc_mem,'),
         ('reg vrc_meta,','reg seven_meta,vrc7,vrc_meta,'),
         ('vrc_meta<=vrc_mem;', 'seven_meta<=seven_mem;vrc7<=seven_meta;vrc_meta<=vrc_mem;'),
         ('loader_boot(.vrc_narrow','loader_boot(.vrc7(seven_mem),.vrc_narrow'))
    sdc=b/'board.sdc'
    pins=[l.replace('|vrc_small}', '|vrc7}').replace('|vrc_meta}', '|seven_meta}') for l in sdc.read_text().splitlines() if '|vrc_small}' in l]
    assert len(pins)==2
    with sdc.open('a') as f:f.write('\n'+'\n'.join(pins)+'\n')
    edit(b/'nes_probe.sv',('input wire vrc_narrow,','input wire vrc7,vrc_narrow,'),
         ("48'd0,vrc_narrow","47'd0,vrc7,vrc_narrow"))
    f=b/'cart_nrom.sv'
    text=f.read_text()
    edit(f,('nes_cart1056 #(.MAPPER(23)) cartridge(','''wire work_on;
nes_cart1056 #(.MAPPER(23)) cartridge(.vrc7(flags[16]),.work_on(work_on),'''),
         ("work_ram=1'b1","work_ram=work_on"),
         ('input wire narrow,vrc4e','input wire vrc7,output wire work_on,input wire narrow,vrc4e'),
         ('reg swap;',"""reg swap,ram_en;
   reg [4:0] bank2;
   assign work_on=!vrc7 || ram_en;"""),
         (text[text.index('   wire write_chr='):text.index('   reg [7:0] reload_value')],"""   wire odd=cpu[3];
   wire write_chr=vrc7 ? (!cpu[5] && page>=10 && page<=13) : (page>=11 && page<=14);
   wire [2:0] index=vrc7 ? {~cpu[13],cpu[12],odd} : {cpu[13:12]-2'd3,a1};
   // A nibble write changes only the addressed half, including in the
   // same-cycle lookahead. No read-modify-write port is needed.
   wire [7:0] shared_pattern=patterns[state_lane];
   wire [7:0] ahead=patterns[lookahead[12:10]];
   wire forward=preview_write && write_chr && index==lookahead[12:10];
   wire [3:0] high=vrc7 ? data[7:4] : data[3:0];
   wire [7:0] predicted={forward && (vrc7 || a0) ? high : ahead[7:4],
                         forward && (vrc7 || !a0) ? data[3:0] : ahead[3:0]};
"""),
         ("wire [63:0] vrc_control={22'd0,pending,cycle_mode,after_ack,enabled,prescaler,counter,reload_value,mirror,swap,bank1,bank0};",
          """wire [30:0] common={pending,cycle_mode,after_ack,enabled,prescaler,counter,reload_value,mirror};
   wire [63:0] vrc_control=vrc7 ? {17'd0,ram_en,bank2,common,bank1,bank0}
                               : {22'd0,common,swap,bank1,bank0};
   wire [30:0] restore=vrc7 ? state_word[40:10] : state_word[41:11];"""),
         ('swap<=0;mirror<=1;', 'swap<=0;bank2<=0;ram_en<=0;mirror<={1\'b0,!vrc7};'),
         ('mirror,swap,bank1,bank0}<=state_word[41:0];',"""mirror}<=restore;
       {bank1,bank0}<=state_word[9:0];
       swap<=!vrc7 && state_word[10];
       {ram_en,bank2}<=vrc7 ? state_word[46:41] : 6'd0;"""),
         (text[text.index('       if(write_cpu)case'):text.index('   assign prg={')],"""       if(write_cpu && (!vrc7 || !cpu[5]))begin
         if(write_chr)begin
           if(vrc7 || !a0)patterns[index][3:0]<=data[3:0];
           if(vrc7 || a0)patterns[index][7:4]<=high;
         end
         case(page)
           8: if(vrc7 && odd)bank1<=data[4:0];else bank0<=data[4:0];
           9: if(vrc7)begin if(!odd)bank2<=data[4:0];end
              else if(a1)swap<=data[1];else mirror<=data[1:0];
           10: if(!vrc7)bank1<=data[4:0];
           14: if(vrc7)begin
                 if(odd)reload_value<=data;
                 else begin ram_en<=data[7];mirror<=data[1:0];end
               end
           15: case(vrc7 ? {1'b1,odd} : {a1,a0})
             0:reload_value[3:0]<=data[3:0];
             1:reload_value[7:4]<=data[3:0];
             2:begin after_ack<=data[0];enabled<=data[1];cycle_mode<=data[2];pending<=0;
               if(data[1])begin counter<=reload_value;prescaler<=341;end
             end
             3:begin enabled<=after_ack;pending<=0;end
           endcase
         endcase
       end
     end
   end
   wire [4:0] bank=cpu[14:13]==3 ? 31 : cpu[14:13]==1 ? bank1 :
                   (cpu[14]^swap) ? (vrc7 ? bank2 : 5'd30) : bank0;
"""))

def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        path=s/'nes_menu_diagnostic.c'
        table=next(l for l in path.read_text().splitlines() if l.startswith('static const unsigned char path_offset'))
        values=list(map(int,table.split('{')[1].split('}')[0].split(',')))
        assert {i+0x7c for i,v in enumerate(values) if v in (99,124)}=={0xa2,0xb1,0xb2,0xb3,0xb4}
        offsets=','.join(str(99 if n==124 else n-6 if n>124 else n) for n in values)
        edit(path,(r'v4r\000',r'v47\000'),(r'vrc7b\000',''),(table,table.split('{')[0]+'{'+offsets+'};'))
        edit(s/'nes_mmc479.h',('[0xb3-0x7c]=72','[0xb4-0x7c]=80,[0xb3-0x7c]=72'))
        edit(s/'nes_run136.inc',(']=0xd6',']=0xde',4),('[0xa2-0x94]=0xde','[0xb4-0x94]=0xde,[0xa2-0x94]=0xde'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1361')
                    data=data.replace(prefix+b'1361',prefix+b'1362')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    {'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
