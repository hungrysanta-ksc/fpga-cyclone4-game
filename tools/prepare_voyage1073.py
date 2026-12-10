"""Generate the Voyage cartridge, loader and memory RTL from the verified ExROM base."""
import re
from prepare_cart_state1059 import OUT as CARTS
from probe_exrom1072 import ROOT

MIXED = ROOT.parent/'probes/nes-compat1070/board-192'
BASE = CARTS/'board-5'

def replace(src, old, new):
    assert src.count(old) == 1, old
    return src.replace(old, new)


def sources(work):
    cart = (BASE/'cart_nrom.sv').read_text()
    cart=replace(cart,"assign SaveStateBus_Dout = SaveStateBus_Adr==32 ? {56'd0,mapper_byte} : 64'd0;",
        """wire [7:0] ext_byte;
assign SaveStateBus_Dout = SaveStateBus_Adr==32 ? {56'd0,mapper_byte} :
   (SaveStateBus_Adr>=33 && SaveStateBus_Adr<=35) ? {56'd0,ext_byte} : 64'd0;""")
    cart=replace(cart,'.state_q(Savestate_MAPRAMReadData)', '.state_q()')
    cart = replace(cart, ' input wire game158_preview_write,',
                   ' input wire restore_bank,ppu_fetch,sprite_window,tall_sprites,\n input wire game158_preview_write,')
    cart = replace(cart, 'wire work_ram,ram_writable;', '''wire work_ram,ram_writable,low_window_work,in_frame;
wire cpu_override,hint_valid;
wire [7:0] cpu_byte,base_byte;
wire work_chip=prg_ain[15] ? prg[15] : low_window_work;
nes_exrom_voyage1073 extension(.clk(clk),.reset(reset),.cpu_tick(ce),
 .state_bank_write(restore_bank && paused),.state_regs(paused && SaveStateBus_Adr>=33 && SaveStateBus_Adr<=35),
 .state_active(Savestate_MAPRAMactive),.state_store(Savestate_MAPRAMWrEn),
 .state_load(SaveStateBus_load && SaveStateBus_wren && SaveStateBus_Adr>=33 && SaveStateBus_Adr<=35),
 .state_reg(SaveStateBus_Adr[1:0]),.state_word(SaveStateBus_Din),.state_address(Savestate_MAPRAMAddr[9:0]),
 .state_byte(ext_byte),.state_q(Savestate_MAPRAMReadData),.state_data(Savestate_MAPRAMWriteData),
 .cpu_read(prg_read),.cpu_write(prg_write),.cpu(prg_ain),.data(prg_din),
 .ppu_fetch(ppu_fetch && chr_read),.sprite_window(sprite_window),.tall_sprites(tall_sprites),
 .ppu(chr_ain_orig),.preview(game148_hint_logic),.chr(chr),.predicted_chr(prediction),.hint_valid(hint_valid),
 .attr_override(has_chr_dout),.attr_data(chr_dout),.cpu_override(cpu_override),
 .cpu_data(cpu_byte),.low_window_work(low_window_work),.in_frame(in_frame));
assign prg_dout=cpu_override ? cpu_byte : base_byte;''')
    cart = replace(cart,'.mapper_data(prg_dout)', '.mapper_data(base_byte)')
    cart = re.sub(r'^assign (?:chr|prediction|chr_dout)=.*;\n','',cart,flags=re.M)
    cart = replace(cart,"25'h3c0000 | prg_ain[12:0]", "{11'h0f0,work_chip,prg_ain[12:0]}")
    cart=replace(cart,"22'h200000 | prediction","hint_valid ? (22'h200000 | prediction) : 22'h3fffff")
    cart = replace(cart,"assign chr_allow=1'b1","assign chr_allow=1'b0")
    cart = replace(cart,"prg_ain==16'h5204;", "cpu_override;")
    cart = replace(cart, ' has_chr_dout,mapper_addr,', ' mapper_addr,')
    # Only the new module owns ExRAM; keep the proven PRG bank and write-protection decoder.
    a=cart.index(' wire ex=cpu[15:10]')
    b=cart.index(' always @(posedge clk)begin',a)
    cart=cart[:a]+" assign mapper_data=cpu[15:8];\n"+cart[b:]
    cart=replace(cart,".state_write(SaveStateBus_load && SaveStateBus_wren && SaveStateBus_Adr==32)",
                 ".state_write(restore_bank && paused && SaveStateBus_Adr==32)")
    a=cart.index("   end else if(state_write)")
    b=cart.index("   endcase",a)+len("   endcase")
    cart=cart[:a]+"""   end else begin
     if(state_write && state_lane==0) {ex_mode,protect2,protect1,mode}<=state_data;
     else if(ce && wr)case(cpu)
       16'h5100:mode<=data[1:0];
       16'h5102:protect1<=data[1:0];
       16'h5103:protect2<=data[1:0];
       16'h5104:ex_mode<=data[1:0];
     endcase
     if((state_write && state_lane==1) || (ce && wr && cpu==16'h5105))nt_map<=reg_data;
     if((state_write && state_lane==2) || (ce && wr && cpu==16'h5114))bank4<=reg_data;
     if((state_write && state_lane==3) || (ce && wr && cpu==16'h5115))bank5<=reg_data;
     if((state_write && state_lane==4) || (ce && wr && cpu==16'h5116))bank6<=reg_data;
     if((state_write && state_lane==5) || (ce && wr && cpu==16'h5117))bank7<=reg_data;
   end"""+cart[b:]
    cart=replace(cart,' reg [7:0] selected;',' wire [7:0] reg_data=state_write ? state_data : data;\n reg [7:0] selected;')
    (work/'cart_nrom.sv').write_text(cart)
    nes = (MIXED/'rtl/nes.v').read_text()
    nes = replace(nes, 'cart_top multi_mapper (', '''cart_top multi_mapper (.restore_bank(Savestate_RAMType==7),.ppu_fetch(ppu_ce),
 .sprite_window(ppu_cycle>=256 && ppu_cycle<320),.tall_sprites(native_pattern_mode[2]),''')
    nes=nes.replace("mr_int && prg_addr[15] && prg_allow","mr_int && prg_linaddr<25'h100000 && prg_allow")
    nes=replace(nes,"(prg_addr[15:13]==3'b100 || prg_addr[15:13]==3'b101)","prg_addr==16'h5105")
    (work/'nes.v').write_text(nes)
    cfg = (MIXED/'nes_probe.sv').read_text().replace("64'h80c0", "64'h0005").replace("21'h07ffff","21'h0fffff")
    (work/'nes_probe.sv').write_text(cfg)


    walker=(BASE/'rtl/savestates.vhd').read_text().replace('word_index<=35','word_index<=36')
    walker=replace(walker,"if palette_word and writing_core='1' then","if (palette_word or (word_index>=33 and word_index<=35)) and writing_core='1' then")
    walker=replace(walker,"word_data <= bus_out_Dout;\n                        subaddr <= resize(word_index(1 downto 0),subaddr'length);","word_data <= bus_out_Dout;\n                        if palette_word then subaddr <= resize(word_index(1 downto 0),subaddr'length); else subaddr <= (others=>'0'); end if;")
    walker=replace(walker,'Save_RAMType <= "110"','Save_RAMType <= "111" when state=palette_byte and writing_core=\'1\' and not palette_word and reset_in=\'0\' else "110"')
    (work/'savestates.vhd').write_text(replace(walker,'16#200000#','16#3c2000#'))
    # Repurpose the CHR-RAM socket for the second PRG chip, including paused access.
    mem=(BASE/'nes_checkpoint_memory.sv').read_text()
    mem=replace(mem,"CHR_RAM!=0 && state_address[24:13]==12'h100","state_address[24:13]==12'h1e1")
    mem=replace(mem,"CHR_RAM!=0 && ppumem_addr[21:13]==9'h100","cpumem_addr[24:13]==12'h1e1")
    mem=replace(mem,"{ppumem_write,cpumem_write,ppumem_write,cpumem_write}","{cpumem_write,cpumem_write,ppumem_write,cpumem_write}")
    mem=replace(mem,"wire ppu=(i==NT || i==CHR);","wire ppu=(i==NT);")
    mem=replace(mem,"q[PRG]:external_cpu_data","q[PRG]:live_sel[CHR]?q[CHR]:external_cpu_data")
    mem=replace(mem,"q[NT]:live_sel[CHR]?q[CHR]:external_ppu_data","q[NT]:external_ppu_data")
    # Both PRG RAM chips now use the same ordinary single-port RAM implementation.
    a=mem.index("end else if(i==CHR && CHR_RAM!=0")
    b=mem.index(" end endgenerate",a)
    mem=mem[:a]+"""end else begin: local_ram
     nes_local_memory_ram #(.AW(WIDTH)) ram(clk,wr,addr,value,q[i]);
   end
"""+mem[b:]
    mem=mem.replace(" assign changed_group=ppu_address[12:7];"," assign changed_group=0; assign chr_scan_data=0; assign chr_changed=0;")
    (work/'nes_checkpoint_memory.sv').write_text(mem)
    loader=(BASE/'nes_rom_loader.sv').read_text().replace("21'h100000","21'h140000")
    loader=replace(loader,"{2'd0,loaded_bytes[19:0]}","{loaded_bytes[20],1'b0,loaded_bytes[19:0]}")
    loader=replace(loader,"byte_address[21:4],byte_address[3:2]","byte_address[21:4],loaded_bytes[20]?byte_address[2:1]:byte_address[3:2]")
    loader=replace(loader,"chip<=byte_address[1]","chip<=loaded_bytes[20]?byte_address[0]:byte_address[1]")
    loader=replace(loader,"lane<=byte_address[0]","lane<=loaded_bytes[20]?byte_address[3]:byte_address[0]")
    loader=replace(loader,"loaded_bytes[19:8]==12'hfff","loaded_bytes[20:8]==13'h13ff")
    (work/'nes_rom_loader.sv').write_text(loader)
    boot=(BASE/'nes_rom_boot.sv').read_text().replace("21'h100000","21'h140000")
    boot=replace(boot,"{1'b0,check_address}","{check_address[20],1'b0,check_address[19:0]}")
    boot=replace(boot,"raw_check_address[20:0]","{raw_check_address[21],raw_check_address[19:0]}")
    (work/'nes_rom_boot.sv').write_text(boot)

def board():
    from shutil import copy2, copytree
    dest=ROOT.parent/'probes/nes-exrom1073/board'
    copytree(MIXED,dest,dirs_exist_ok=True)
    sources(dest)
    (dest/'nes.v').replace(dest/'rtl/nes.v')
    (dest/'savestates.vhd').replace(dest/'rtl/savestates.vhd')
    copy2(ROOT/'rtl/nes_exrom_voyage1073.sv',dest)
    # Geometry and CRC keep the complete 21-bit count through host/loader CDC.
    for f in ('nes_rom_spi.sv','nes_checkpoint_spi.sv','cdc576.sdc'):
        copy2(BASE/f,dest/f)
    def patch(name, pairs):
        file=dest/name
        s=file.read_text()
        for old,new in pairs:
            assert old in s,(name,old)
            s=s.replace(old,new)
        file.write_text(s)
    for f in ('nes_spi_boot','nes_live_joint','nes_source_epoch207'):
        file=dest/(f+'.sv')
        s=file.read_text()
        for signal in ('loaded_bytes','out_loaded_bytes','check_address','check_response_address'):
            s=s.replace('[19:0] '+signal,'[20:0] '+signal)
        file.write_text(s.replace("20'hc0000","21'h140000"))
    patch('nes_rom_spi.sv',[("8'h84,flags","8'h8c,flags")])
    patch('nes_rom_service.sv',[("[18:0]","[19:0]"),("[18:3]","[19:3]"),("[15:0] cpu_line_tag","[16:0] cpu_line_tag"),
          (",2'b00,",",1'b0,"),("next_ppu ? {1'b0,","next_ppu ? {2'b0,"),("25'h80000","25'h100000"),
          (" && !(ppumem_addr[21:12]==10'h202)",""),(" && !(ppu_prefetch_address[21:12]==10'h202)","")])
    live=dest/'nes_live_joint.sv'
    s=live.read_text().replace("ppu_from_rom || (memory_ready && (ppumem_addr[21:12]==10'h202))","ppu_from_rom")
    a=s.index(' nes_mixed_snapshot1067')
    b=s.index(' assign RAM_ADDR',a)
    live.write_text(s[:a]+""" assign snapshot_ready=1; assign snapshot_conflict=0; assign chr_unchanged=1;
 assign chr_ready=0; assign chr_idle=1; assign chr_reply=0; assign chr_error=0;
 assign chr_q=0; assign chr_reply_addr=0; assign chr_reply_gen=0; assign scan_addr=0;
"""+s[b:])
    patch('nes_source_tile192.sv',[("ram_selected=(chr_addr[17:12]==6'h2)","ram_selected=1'b0")])
    # The physical ROM is immutable; capture metadata still carries real physical tags.
    with (dest/'board.qsf').open('a') as qsf:
        qsf.write('\nset_global_assignment -name SYSTEMVERILOG_FILE nes_exrom_voyage1073.sv\n')
    return dest

def arm(mode):
    from shutil import copytree
    from probe_exrom1072 import OUT as previous
    dest=previous.parent/'nes-exrom1073'/mode/'link'
    copytree(previous/mode/'link',dest,dirs_exist_ok=True)
    src=dest/'src'
    def change(name,old,new):
        file=src/name
        file.write_text(replace(file.read_text(),old,new))
    change('nes_cartridge_header.h',' if(c->format==NES_20) {',''' if(c->format==NES_20) {
  if(c->mapper==5 && !c->submapper && c->wiring==2 && c->work_ram==0x77 &&
     !c->pattern_ram && c->prg_size==1048576 && c->chr_size==262144)return 0x8c;''')
    change('nes_menu_diagnostic.c',' [0x84-0x7c]', ' [0x8c-0x7c]="/sd2snes/nes-ex5.bi3",\n [0x84-0x7c]')
    # Board filenames share their directory, prefix and suffix. Keep the selected
    # path alive during FPGA programming, including SD directory scans.
    names=src/'nes_menu_diagnostic.c'
    menu=names.read_text()
    a=menu.index('static const char *const boards[]')
    b=menu.index('#include "nes_cartridge_header.h"',a)
    stems=re.findall(r' (\[0x[0-9a-f]+-0x7c\])="/sd2snes/nes-([a-z0-9-]+)\.bi3"',menu[a:b])
    assert len(stems)==14 and max(len(stem) for _,stem in stems)==6
    table='static const char boards[][7]={\n'+''.join(f' {idx}="{stem}",\n' for idx,stem in stems)
    menu=menu[:a]+table+'};\nstatic char nes_board_file[sizeof "/sd2snes/nes-chrrom.bi3"];\n'+menu[b:]
    a=menu.index('   nes_board_file=(unsigned)')
    b=menu.index('if(!nes_board_file)id=0;',a)+len('if(!nes_board_file)id=0;')
    menu=menu[:a]+'''   unsigned index=id-0x7c;
   if(index>=sizeof boards/sizeof *boards || !boards[index][0])id=0;
   else snprintf(nes_board_file,sizeof nes_board_file,"/sd2snes/nes-%s.bi3",boards[index]);'''+menu[b:]
    names.write_text(menu)
    change('nes_mmc479.h','NES_PATTERN_RAM || nes_board_id==0x83','NES_PATTERN_RAM || nes_board_id==0x83 || nes_board_id==0x8c')
    change('nes_savefile.c','id.rom_bytes==0x100000u)', 'id.rom_bytes==0x100000u || (nes_board_id==0x8c && id.rom_bytes==0x140000u))')
    change('nes_savefile.h','id.rom_bytes==0x100000u ?', 'id.rom_bytes>=0x100000u ?')
    # This profile lacks split-screen and MMC5 IRQ/audio; the matching header alone
    # cannot prove a new image uses only these tested registers.
    file,crc=('nes_h1_stm32.c','expected_crc') if mode=='debug' else ('nes_retail_preload1054.inc','~crc')
    change(file,'(nes_board_id==0x84 &&',f'(nes_board_id==0x8c && {crc}!=0x806521a1u) || (nes_board_id==0x84 &&')
    if mode=='debug':
        for name in ['nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c']:
            file=src/name;s=file.read_text()
            file.write_text(s.replace('1072','1073'))
    (src/'nes_h1_stm32.c').touch()
    return dest

if __name__=='__main__':
    import sys
    if sys.argv[1:] in (['debug'],['release']):
        print(arm(sys.argv[1]))
    else:
        print(board())
