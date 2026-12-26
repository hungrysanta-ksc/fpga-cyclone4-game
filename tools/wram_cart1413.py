# SPDX-License-Identifier: MIT
"""MMC5 with 1 MiB PRG, 32 KiB banked NVRAM and 8 KiB pattern RAM."""
from play_cart1413 import OUT,edit
import sys,shutil,re
P=OUT.parent
BASE=P/'nes-window1338/trial02/m5u'
SX=P/'nes-window1336/trial03/sxu'

def generate(path):
    b=path/'m5f'
    shutil.copytree(BASE,b)
    # No new M9Ks. As on SXROM, PRG RAM uses the upper 32 KiB and
    # the snapshot owns a disjoint range only during the CPU slack slot.
    f=b/'nes_checkpoint_memory.sv'
    sx=(SX/f.name).read_text()
    ram=sx[sx.index('end else if(i==PRG)'):sx.index('end else if(i!=CHR)')]
    edit(f,('input wire clk, reset, paused,','''output wire [18:0] sx_addr, output wire sx_oe,sx_we,input wire [7:0] sx_data,output wire [7:0] sx_out,output wire sx_drive,
 input wire clk, reset, paused,'''),
        ('reg [12:0] scrub;','wire sx_cleared; reg [12:0] scrub;'),
        ("if(&scrub) init_done<=1;","if(&scrub) init_done<=sx_cleared;"),
        ("[24:13]==12'h1e0","[24:15]==10'h078",2),
        ('end else if(i!=CHR)',ram+'end else if(i!=CHR)'))
    with f.open('ab') as h:h.write(('\n'+sx[sx.index('module nes_sxrom_sram1065'):]).encode())
    f=b/'nes_live_joint.sv'
    sx=(SX/f.name).read_text()
    mux=sx[sx.index(' wire [18:0] snapshot_addr;'):sx.index(' wire fine_receipt;')]
    edit(f,('wire native_fill_slot,native_core_safe;', 'wire shadow_slot,native_fill_slot,native_core_safe;'),
        ('wire [12:0] bat_addr;', 'wire [14:0] bat_addr;'),
        ("(bat_read||bat_write)?{12'h1e0,bat_addr}", "(bat_read||bat_write||bat_pending)?{10'h078,bat_addr}"),
        ('wire [12:0] scan_addr;', '''wire [18:0] battery_addr;wire [7:0] battery_out;
 wire battery_oe,battery_we,battery_drive;
 wire [12:0] scan_addr;'''),
        ('local_memory(.chr_scan_address', 'local_memory(.sx_addr(battery_addr),.sx_oe(battery_oe),.sx_we(battery_we),.sx_data(RAM_DATA),.sx_out(battery_out),.sx_drive(battery_drive),.chr_scan_address'),
        ("assign RAM_DATA=sram_drive?sram_data:8'hzz;",mux),
        ('nes_chr_snapshot snapshot(', 'nes_chr_snapshot snapshot(.slot(slot),'),
        ('.ram_addr(RAM_ADDR),.oe_n(RAM_OE),.we_n(RAM_WE)', '.ram_addr(snapshot_addr),.oe_n(snapshot_oe),.we_n(snapshot_we)'))
    edit(b/'nes_chr_snapshot.sv',('input wire clk, reset, changed','input wire slot, clk, reset, changed'),
        ("{6'h3f,bus_addr}","{6'h3a,bus_addr}"),('assign ready=!reset','assign ready=slot && !reset'),('SETUP:begin','SETUP:if(slot)begin'))
    edit(b/'nes_probe.sv',('output wire native_fill_slot,','output wire shadow_slot,native_fill_slot,'),
        ('NES core(.native_fill_slot','NES core(.shadow_slot(shadow_slot),.native_fill_slot'))
    edit(b/'rtl/nes.v',('output wire native_fill_slot,','output wire shadow_slot,native_fill_slot,'),
        ('assign native_fill_slot=', 'assign shadow_slot=div_cpu==2 && !corepause_active;\nassign native_fill_slot='))
    edit(b/'cart_nrom.sv',('wire work_ram,ram_writable;', 'wire [1:0] work_page;wire work_ram,ram_writable;'),
        ('cartridge(.state_write','cartridge(.work_page(work_page),.state_write'),
        ("work_ram ? (25'h3c0000 | prg_ain[12:0])","work_ram ? (25'h3c0000 | {work_page,prg_ain[12:0]})"),
        ('output wire [19:0] prg,output wire ram_selected', 'output wire [1:0] work_page,output wire [19:0] prg,output wire ram_selected'),
        ("wire [63:0] regs={16'd0,bank7", "reg [1:0] work;\n wire [63:0] regs={14'd0,work,bank7"),
        (' assign ram_writable=protect1', " assign work_page=cpu[15]?selected[1:0]:work;\n assign ram_writable=protect1"),
        ('begin mode<=3;', 'begin work<=0;mode<=3;'),
        ('{bank7,bank6,bank5,bank4,nt_map,ex_mode,protect2,protect1,mode}<=state_word[47:0];',
         '{work,bank7,bank6,bank5,bank4,nt_map,ex_mode,protect2,protect1,mode}<=state_word[49:0];'),
        ("16'h5114:bank4", "16'h5113:work<=data[1:0];\n     16'h5114:bank4"))
    edit(b/'nes_checkpoint_spi.sv',('WORDS=2785','WORDS=5857'),
         ('[12:0] bat_addr','[14:0] bat_addr'),('index<8192','index<32768'),
         ('bat_addr<=index[12:0]','bat_addr<=index[14:0]'),
         ("{4'd0,stream_addr[12:1]}","{3'd0,stream_addr[13:1]}"),("{3'b0,bat_addr}","{1'b0,bat_addr}"))
    edit(b/'rtl/savestates.vhd',
         ('word_index : unsigned(11','word_index : unsigned(12'),('1760,2784','1760,5856'),
         ('000015C2','00002DC2'),('offset : unsigned(12','offset : unsigned(14'),
         ('offset <= resize(subaddr,13) when state=palette_byte else ram_word & subaddr(2 downto 0);',
          '''offset <= resize(subaddr,15) when state=palette_byte else
       (word_index(11 downto 0)-to_unsigned(1761,12)) & subaddr(2 downto 0) when region=5 else
       "00" & ram_word & subaddr(2 downto 0);'''),
         ('region_base(region)/8192,12','region_base(region)/32768,10'),
         ('word_index(11 downto 2)=to_unsigned(2,10)','word_index(12 downto 2)=to_unsigned(2,11)'),
         ('to_unsigned(last_word(region),12)','to_unsigned(last_word(region),13)'),
         ('savestate_address/8192,13','savestate_address/16384,12'),('to_unsigned(1,12)','to_unsigned(1,13)',2))
    # Keep 84/B5 unaffected, including CPU cache, slot sizes and power-on wiring.
    edit(b/'nes_rom_spi.sv',("mu_bound ? (mu_small ? 8'hb5 : 8'h84) : 8'hcd","8'hc1"),
         ("(arg & 8'hfa)!=8'h42","(arg & 8'hfe)!=8'h02"),
         ('mu_small<=pending_arg[2];','mu_small<=0;'))
    f=b/'board.sdc'
    f.write_bytes(('\n'.join(l for l in f.read_text().splitlines() if '|mu_meta}' not in l)+'\n').encode())
    f=b/'nes_live_joint.sv'
    f.write_bytes(('\n'.join(l for l in f.read_text().splitlines() if 'mu_meta' not in l).replace('wire mu_mem;','wire mu_mem; wire mu_small=0;')+'\n').encode())
    f=b/'nes_rom_service.sv'
    edit(f,('cpu_line_valid[cpumem_addr[2:0]] && cpu_line_tag[cpumem_addr[2:0]]==cpumem_addr[19:3]','cpu_cached && cpu_tag==cpumem_addr[19:0]'),('cpu_line_byte[cpumem_addr[2:0]]','cpu_byte'))
    f.write_bytes(('\n'.join(l for l in f.read_text().splitlines() if 'cpu_line_' not in l)+'\n').encode())

    # The banked-RAM game also uses the MMC5 scanline split during battle.
    # Keep the same scanline edge and read-to-ack policy as profile 1153.
    edit(b/'rtl/nes.v', ('cart_top multi_mapper (',
        'cart_top multi_mapper (.line(scanline_ppu),.dot(ppu_cycle),.render(ppu_ce && |native_display_mask[4:3]),'))
    edit(b/'cart_nrom.sv',('module cart_top(', 'module cart_top(input [8:0] line,dot,input render,'),
         ('cartridge(.work_page', 'cartridge(.line(line),.dot(dot),.rd(prg_read),.irq(irq),.render(render),.work_page'),
         ('assign irq=0;', ''),
         ('input wire clk,reset,ce,wr,', 'input wire [8:0] line,dot,input wire render,rd,output wire irq,input wire clk,reset,ce,wr,'),
         ("wire [63:0] regs={14'd0,work,",'''reg pending,enabled;
 reg [7:0] compare_line;
 assign irq=enabled && pending;
 always @(posedge clk)begin
   if(reset)begin compare_line<=0;pending<=0;enabled<=0;end
   else if(state_write){pending,enabled,compare_line}<=state_word[59:50];
   else begin
     if(render && dot==3 && line<240 && line!=0 && line==compare_line)pending<=1;
     if(ce && rd && cpu==16'h5204)pending<=0;
     if(ce && wr && cpu==16'h5204)enabled<=data[7];
     if(ce && wr && cpu==16'h5203)compare_line<=data;
   end
 end
 wire [63:0] regs={4'd0,pending,enabled,compare_line,work,'''),
         ("cpu==16'h5204 ? 8'd0","cpu==16'h5204 ? {pending,line<240,6'd0}"))
    from arm_cart1413 import loader_codes
    loader_codes(b)
    from build_nes_palette1242 import palette
    palette(b)

if __name__=='__main__':generate(OUT/sys.argv[1])
