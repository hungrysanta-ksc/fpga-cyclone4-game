"""Build 256/128 KiB Bandai with a 128-byte serial EEPROM."""
from play_cart1135 import OUT,PRIOR,ROOT,CARTS
from prepare_cart1129 import edit,copytree
from shutil import copyfile

def board():
    b=OUT/'b159'
    copytree(OUT.with_name('nes-cart1104')/'m4b',b,dirs_exist_ok=True)
    f=b/'cart_nrom.sv'
    old=f.read_text()
    f.write_text(old[old.index('module cart_top('):old.index('wire [18:0] game148_chr_offset;')]+
                 (ROOT/'tests/nes-functional/bandai1135.svh').read_text())
    edit(b/'nes_probe.sv',("64'd4","64'd159"))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h95","snapshot<={8'ha9"))
    edit(b/'rtl/nes.v',('.mapper_data_in    (bram_din)', '.mapper_data_in    (cpumem_din)'),
         ('.prg_from_ram      (from_data_bus)', '.prg_from_ram      (open_bus_data)'),
         ('assign cpumem_write = prg_write && prg_allow;', 'assign cpumem_write = bram_write || (prg_write && prg_allow);'),
         ('assign cpumem_dout  = prg_din;', 'assign cpumem_dout  = bram_write ? bram_dout : prg_din;'))
    # Keep the common checkpoint length. Padding reads as zero and
    # cannot overwrite the EEPROM through an aliased upper address.
    edit(b/'nes_checkpoint_memory.sv',
         ('reg [12:0] scrub;', 'reg [10:0] scrub;'),
         ('read_sel<=state_sel;', 'read_sel<=(state_sel[PRG] && |state_address[12:7]) ? 4\'d0 : state_sel;'),
         ('(i==CPU || i==NT)?11:13;', '(i==PRG)?7:11;'),
         ('(clear_mem && (WIDTH==13 || scrub<2048)) || (service && state_write)', 'clear_mem || (service && state_write && (i!=PRG || ! (|state_address[12:7])))'))
    # PRG has 18 address bits, CHR has 17. The range and reply
    # comparators still check all bus bits before accepting data.
    edit(b/'nes_rom_service.sv',
         ('reg [15:0] cpu_line_tag','reg [14:0] cpu_line_tag'),
         ('cpumem_addr[18:3]', 'cpumem_addr[17:3]'),
         ('pending_address[18:3]', 'pending_address[17:3]'),
         ('reg [17:0] ppu_previous_tag','reg [16:0] ppu_previous_tag'),
         ('reg [17:0] ppu_tag','reg [16:0] ppu_tag'),
         ('row_address[17:0]', 'row_address[16:0]'),
         ('hint_address[17:0]', 'hint_address[16:0]'),
         ('ppu_tag<=pending_address[17:0]', 'ppu_tag<=pending_address[16:0]'),
         ("{1'b0,(use_prefetch", "{2'b00,(use_prefetch"))
    # The CPU address is launched on the rising edge. Use the opposite
    # edge for the immutable cache lookup. Keep the live reply bypass.
    edit(b/'nes_rom_service.sv',
         ('reg [14:0] cpu_line_tag[0:7];reg [7:0] cpu_line_byte[0:7];integer cache_index141;', '''
 (* ramstyle="M9K, no_rw_check" *) reg [22:0] cpu_store[0:7];
 reg [22:0] cpu_lookup;
 always @(negedge clk) cpu_lookup<=cpu_store[cpumem_addr[2:0]];'''),
         (' assign cpu_valid=', ''' always @(posedge clk)
  if(!reset && !fault && response_ok && !pending_ppu)
   cpu_store[pending_address[2:0]]<={pending_address[17:3],rom_data};
 assign cpu_valid='''),
         ('cpu_line_tag[cpumem_addr[2:0]]','cpu_lookup[22:8]'),
         ('cpu_line_byte[cpumem_addr[2:0]]','cpu_lookup[7:0]'),
         ('for(cache_index141=0;cache_index141<8;cache_index141=cache_index141+1)begin cpu_line_tag[cache_index141]<=0;cpu_line_byte[cache_index141]<=0;end',''),
         ('cpu_line_tag[pending_address[2:0]]<=pending_address[17:3];cpu_line_byte[pending_address[2:0]]<=rom_data;',''))
    other=OUT.with_name('nes-cart1124')/'fm1'
    for file in ['nes_sink_bridge165.sv','nes_sink_bus165.sv','nes_sink_spi165.sv']:
        assert (b/file).read_bytes()==(other/file).read_bytes()
    for file in ['nes_native_raster181.sv','sink-program.hex']:
        copyfile(other/file,b/file)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' if(c->mapper==69 &&'
    edit(s/'nes_cartridge_header.h',(anchor,''' if(c->mapper==159 && !c->submapper && !c->diskdude && c->wiring==2 &&
    c->prg_size==262144 && c->chr_size==131072 && !c->pattern_ram &&
    (c->format==NES_20 ? c->work_ram==0x10 : !c->work_ram))return 0xa9;
'''+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"t48\0";',r'"t48\0" "b159\0";'),('index>=45','index>=46'))
    edit(s/'nes_mmc479.h',('return index<45;', 'return index<46;'))
    edit(s/'nes_savefile.h',('nes_battery_bytes(void){return ', 'nes_battery_bytes(void){return nes_board_id==0xa9 ? 128u : '))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1134',b'debug1135').replace(b'DEBUG1134',b'DEBUG1135').replace(b'edition=1134',b'edition=1135'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
