"""Wide MMC5 state and mode-specific cartridge generation. No changes to 1159."""
from prepare_cart1159 import OUT as PRIOR,copytree,edit
from pathlib import Path
from shutil import copyfile
OUT=PRIOR.with_name('nes-cart1160')
SRC=PRIOR.with_name('nes-cart1153')/'m5d'
HERE=Path(__file__).parent
RAM={'gaiden':8192,'z2':16384}
def walker(b,tag):
    size=RAM[tag]
    words=33505+size//8
    assert words in (34529,35553)
    copyfile(PRIOR/'ports'/tag/'nes_checkpoint_spi.sv',b/'nes_checkpoint_spi.sv')
    assert f'WORDS={words}' in (b/'nes_checkpoint_spi.sv').read_text()
    n=b/'rtl/savestates.vhd'
    ext='' if size==8192 else '''                  "00011110000" & std_logic_vector(word_index(10 downto 0)-to_unsigned(737,11)) & std_logic_vector(subaddr(2 downto 0)) when region=5 else
'''
    edit(n,('word_index : unsigned(13','word_index : unsigned(15'),
         ('65,97,98,1122,1378,1634','65,97,225,32993,33249,33505'),
         ('8416,8672,8928,9952',f'32992,33248,33504,{words-1}'),('00004DC2',f'{words*2:08X}'),
         ('"000100000" & std_logic_vector(word_index(12 downto 0)-to_unsigned(225,13))','"0001000" & std_logic_vector(word_index(14 downto 0)-to_unsigned(225,15))'),
         ('when region=2 else\n','when region=2 else\n'+ext),
         ('word_index(13 downto 2)=to_unsigned(2,12)','word_index(15 downto 2)=to_unsigned(2,14)'),
         ('last_word(region),14','last_word(region),16'),('savestate_address/32768,11','savestate_address/131072,9'),
         ('word_index <= to_unsigned(1,14)','word_index <= to_unsigned(1,16)'))
def mapper(b,tag):
    f=b/'cart_nrom.sv'
    old=f.read_text()
    h=old[:old.index('// 8 KiB PRG')].replace("SaveStateBus_Adr==32 ?", "SaveStateBus_Adr==32 || SaveStateBus_Adr==33 ?")
    t=old[old.index('assign prg_aout'):]
    if tag=='z2':
        t=t.replace("25'h3c0000 | prg_ain[12:0]","25'h3c0000 | {wbank,prg_ain[12:0]}")
    logic=(HERE/'mapper1160.sv').read_text().replace('@PAIR@',str(int(tag=='z2')))
    t=t.replace("assign prg_bus_write=prg_ain==16'h5204;", "assign prg_bus_write=ex_select || prg_ain==16'h5204;")
    assert 'prg_bus_write=ex_select' in t
    f.write_text(h+logic+'\n'+t)
    # The live board ties the observer address low and never consumes it.
    # During pause the ordinary OAM read port can serve the state walker.
    f=b/'rtl/ppu.sv'
    s=f.read_text()
    start=s.rindex('altsyncram #',0,s.index(' shared_native_0('))
    end=s.index('assign native_oam_data=',start)
    assert 'shared_native_1(' in s[start:end] and 'shared_copy' not in s[start:end]
    s=s[:start]+'assign primary_native=primary_main;\n'+s[end:]
    s=s.replace('wire [4:0] primary_row=', 'wire [4:0] primary_row=Savestate_OAMRdEn ? Savestate_OAMAddr[7:3] : ')
    f.write_text(s)
def board(tag,root=OUT):
    b=root/tag
    copytree(SRC,b,dirs_exist_ok=True)
    walker(b,tag)
    mapper(b,tag)
    for name in ('nes_rom_loader','nes_rom_boot','nes_source_epoch207','nes_rom_service'):
        edit(b/(name+'.sv'),("h040000","h100000"))
    edit(b/'nes_rom_loader.sv',("12'h3ff","12'hfff"))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'hb6","snapshot<={8'h"+('b8' if tag=='gaiden' else 'b9')))
    edit(b/'nes_probe.sv',("21'h03ffff","21'h0fffff"),("20'h01fff","20'h3ffff"))
    c=b/'cdc576.sdc'
    lines=(PRIOR.with_name('nes-cart1152')/'m5s/cdc576.sdc').read_text().splitlines()
    c.write_text('\n'.join(x for l in lines for x in ([l,l.replace('[18]','[19]')] if 'address_hold[18]' in l and 'check_response_address[18]' in l else [l]))+'\n')
    # 0x78 is used only by the DQ4 movement logger. Preserve offer timing
    # and return an explicitly invalid record on these two MMC5 boards.
    n=b/'nes_display1010.sv'
    h=n.read_text().split(' reg clear_record;')[0]
    assert 'output wire offer_phase' in h
    n.write_text(h+""" reg clear_record;
 reg [14:0] clock_count;
 always @(posedge clk) begin
   clear_record<=reset || !active || cancel;
   clock_count<=clear_record ? 15'd0 : clock_count+1'b1;
 end
 assign offer_phase=clock_count[14];
 assign reply=0;
endmodule
""")
    edit(b/'nes_plan_batch206.sv',('ramstyle="logic" *) reg [13:0] alternate','ramstyle="M9K" *) reg [13:0] alternate'))
    if tag=='z2':
        # CHR is supplied by the frozen SRAM. The ROM hint output has
        # no consumer here, but its speculative payload reads cost logic.
        drop_unused_scan(b)
        # One local shift-enable for the seven reply bytes. The snapshot
        # and command still sample on the eighth edge of the first byte.
        n=b/'nes_rom_spi.sv'
        s=n.read_text()
        start=s.index('      0:begin',s.index('     case(byte_count)'))
        end=s.index('      1:offset',start)
        capture=s[s.index('       if(incoming',start):s.index('      end',start)]
        s=s[:start]+s[end:]
        assert s.count('byte_count>=1 && byte_count<=7')==2
        s=s.replace(' reg [55:0] snapshot;', """ reg [55:0] snapshot;
 reg first_reply,shift_reply;
 always @(posedge mem_clk or posedge reset)begin
  if(reset)begin first_reply<=0;shift_reply<=0;end
  else if(ss_sync[1])begin first_reply<=0;shift_reply<=0;end
  else if(sck_sync[1] && !sck_previous)begin
   first_reply<=bit_count==6 && byte_count==0;
   if(byte_last)shift_reply<=byte_count<7;
  end
 end""").replace('byte_count>=1 && byte_count<=7','shift_reply')
        s=s.replace("    if(shift_reply)snapshot", "    if(first_reply)begin\n"+capture+"    end else if(shift_reply)snapshot")
        assert 'else if(shift_reply)snapshot' in s
        n.write_text(s)
        # Register the terminal-count guard one increment early. Saturate
        # on the same BEGIN as before, without a 32-bit feedback decode.
        edit(b/'nes_source_epoch207.sv',
             ('reg exhausted;', 'reg exhausted,at_limit;'),
             ('serial<=0;exhausted<=0;', 'serial<=0;exhausted<=0;at_limit<=0;'),
             ("if(serial==32'hffffffff)exhausted<=1;", "if(at_limit)exhausted<=1;"),
             ('serial<=next_serial;', "serial<=next_serial;at_limit<=serial==32'hfffffffe;"))
    memory(b,tag)
    return b
def drop_unused_scan(b):
    src=(b/'nes_source_tile192.sv').read_text()
    assert 'assign hint_ready=1;' in src and src.count('hint')==5
    n=b/'nes_plan_batch206.sv'
    s=n.read_text()
    begin=s.index(' // Capture the bundled word')
    end=s.index(' integer i;\n always @(posedge nes_clk or posedge nr)',begin)
    n.write_text(s[:begin]+''' assign hint=0;
 assign hint_tag=0;
 assign hint_mask=0;
 always @(posedge nes_clk)data<=payload[{reader,9'(offset+{4'd0,at})}];
'''+s[end:])
    c=b/'cdc576.sdc'
    lines=c.read_text().splitlines(True)
    removed=[x for x in lines if '|spec_key[' in x]
    assert len(removed)==22 and all('transport|spec_key[' in x for x in removed)
    c.write_text(''.join(x for x in lines if x not in removed))

def memory(b,tag):
    n=b/'nes_checkpoint_memory.sv'
    s=n.read_text().split('// Live CHR')[0]
    s=s.replace('ppumem_read, render,','ppumem_read, slot, input wire request, output wire grant,')
    s=s.replace('[12:0] chr_scan_address','[17:0] chr_scan_address').replace('[17:0] boot','[19:0] boot')
    s=s.replace("state_address[24:16]==9'h20","state_address[24:18]==7'h08").replace("ppumem_addr[21:16]==6'h20","ppumem_addr[21:18]==4'h8")
    s=s.replace('nes_pattern64 patterns','nes_pattern256 patterns').replace('.render(render)', '.slot(slot && !paused),.request(request),.grant(grant)')
    s=s.replace('ppumem_addr[15:0]','ppumem_addr[17:0]').replace('state_address[15:0]','state_address[17:0]')
    if tag=='z2':
        s=s.replace("[24:13]==12'h1e0","[24:14]==11'hf0").replace('wire [12:0] scrub=boot[12:0]','wire [13:0] scrub=boot[13:0]')
        s=s.replace('wire [12:0] service_address=clear_mem ? scrub : state_address[12:0]', 'wire [13:0] service_address=clear_mem ? scrub : state_address[13:0]')
        s=s.replace('wire [12:0] cpu_address=service_cycle ? service_address : cpumem_addr[12:0]','wire [13:0] cpu_address=service_cycle ? service_address : cpumem_addr[13:0]')
        s=s.replace('wire [12:0] ppu_address','wire [13:0] ppu_address')
        s=s.replace(')?11:13;',')?11:(i==PRG?14:13);').replace('WIDTH==13','WIDTH>=13')
    n.write_text(s+(HERE/'pattern1160.sv').read_text())
    n=b/'nes_chr_snapshot.sv'
    edit(n,('[12:0] scan_addr','[17:0] scan_addr'),('input wire stable,invalid','input wire stable,invalid,grant'),
        ('held && idle','held && idle && grant'),('scan_addr=read_addr[12:0]','scan_addr=read_addr'),
        ('read_gen!=owner || |read_addr[17:13]','read_gen!=owner'))
    n=b/'nes_live_joint.sv'
    s=n.read_text().replace("ppumem_addr[21:16]==6'h20","ppumem_addr[21:18]==4'h8").replace("{ppumem_addr[21:16],3'd0,ppumem_addr[12:0]}",'ppumem_addr')
    s=s.replace('wire [12:0] scan_addr;',"""reg mirror_slot;
 always @(posedge clk)mirror_slot<=tap_ce;
 wire chr_grant,chr_req;
 wire [17:0] scan_addr;""").replace('wire chr_req,chr_cancel','wire chr_cancel')
    s=s.replace('.render(tap_ce && scanline<240 && |native_display_mask[4:3])','.slot(mirror_slot),.request(chr_req),.grant(chr_grant)')
    s=s.replace('snapshot(.fine_receipt','snapshot(.grant(chr_grant),.fine_receipt')
    if tag=='z2':s=s.replace('[12:0] bat_addr','[13:0] bat_addr').replace("{12'h1e0,bat_addr}","{11'hf0,bat_addr}")
    n.write_text(s)
def arm(mode):
    # Internal links only. No SD image until gameplay, save/reload and
    # on-screen capture have been checked with the final board.
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    for f in src.glob('nes_*.c'):
        f.write_bytes(f.read_bytes().replace(b'debug1159',b'debug1160').replace(b'DEBUG1159',b'DEBUG1160').replace(b'edition=1159',b'edition=1160'))
        f.touch()
    edit(src/'nes_cartridge_header.h',
         ('return 0xb7;',"""return 0xb7;
 if(c->format==NES_20 && c->mapper==5 && !c->submapper && c->wiring==2 &&
    c->prg_size==1048576 && !c->chr_size && c->pattern_ram==12) {
  if(c->work_ram==0x70)return 0xb8;
  if(c->work_ram==0x80)return 0xb9;
 }"""))
    edit(src/'nes_menu_diagnostic.c',(r'"m5z\0";',r'"m5z\0" "m5g\0" "m5p\0";'),('index>=60','index>=62'))
    edit(src/'nes_mmc479.h',('index<60;', 'index<62;'),('return index==58','return (index&~1u)==60 || index==58'))
    edit(src/'nes_savefile.c',('if(nes_board_id==0xb6)return 79624u;',"""if(nes_board_id==0xb6)return 79624u;
    if(nes_board_id==0xb8)return 34529u*8;
    if(nes_board_id==0xb9)return 35553u*8;"""))
    edit(src/'nes_savefile.h',('return nes_board_id==0xaa ?', 'return nes_board_id==0xb9 ? 16384u : nes_board_id==0xaa ?'))
    edit(src/'nes_checkpoint_gpio.inc',('if((nes_board_id==0xb6', 'if(((nes_board_id&0xfe)==0xb8 || nes_board_id==0xb6'))
    edit(src/'nes_checkpoint_host.c',('i<1024;i++','i<2048;i++'))
    if mode=='debug':
        edit(src/'nes_runtime_board165.inc',('buf[1]=1159;', 'buf[1]=1160;'))

if __name__=='__main__':
    for tag in RAM:board(tag)
    for mode in ("debug","release"):arm(mode)
