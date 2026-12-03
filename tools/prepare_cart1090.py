"""MMC1 with independent 16 KiB pattern RAM and 32 KiB save RAM."""
from shutil import copytree
from prepare_cart1089 import ROOT, OUT as PRIOR, edit
from prepare_sxrom1065 import BOARD

OUT = PRIOR.with_name("nes-cart1090")


def board():
    d = OUT/"board"
    copytree(BOARD, d, dirs_exist_ok=True)
    # Same 512 KiB epoch admission and registered saturation as SUROM.
    from prepare_surom1085 import OUT as SUROM
    from shutil import copyfile
    copyfile(SUROM/"board/nes_source_epoch207.sv",d/"nes_source_epoch207.sv")
    edit(d,"nes_rom_spi.sv",("snapshot<={8'h86","snapshot<={8'h80"))
    edit(d,"cart_nrom.sv",
         ("[12:0] chr, prediction","[13:0] chr, prediction"),
         ("[12:0] chr_address, predicted_chr","[13:0] chr_address, predicted_chr"),
         ("assign chr_address = {control", """// CHR A13 uses bit 1 even in 8 KiB mode. Bits 2..4 retain the SX pins.
 wire [4:0] selected = (control[4] && ppu_address[12]) ? chr1 : chr0;
 assign chr_address = {selected[1],control"""),
         ("wire select_chr1 = lookahead[12];","wire select_chr1 = new_mode && lookahead[12];"),
         ("wire chr_bit =","wire [1:0] chr_bit ="),
         ("? shifted[0] :","? shifted[1:0] :"),
         ("(select_chr1 ? chr1[0] : chr0[0])","(select_chr1 ? chr1[1:0] : chr0[1:0])"),
         ("{new_mode ? chr_bit : select_chr1,","{chr_bit[1],new_mode ? chr_bit[0] : lookahead[12],"))
    edit(d,"rtl/nes.v",("output wire native_fill_slot,","output wire shadow_slot, native_fill_slot,"),
         ("assign native_fill_slot=", """// CPU work RAM writes use phases 6..10, reads sample at phase 12.
assign shadow_slot=div_cpu==2 && !corepause_active;
assign native_fill_slot="""))
    edit(d,"nes_probe.sv",("output wire native_fill_slot,","output wire shadow_slot, native_fill_slot,"),
         ("NES core(","NES core(.shadow_slot(shadow_slot),"),("20'h01fff","20'h03fff"))
    edit(d,"nes_checkpoint_spi.sv",("WORDS=5730","WORDS=6754"))
    edit(d,"rtl/savestates.vhd",("1122,1378,1634","2146,2402,2658"),
         ("1121,1377,1633,5729","2145,2401,2657,6753"),("00002CC4","000034C4"),
         ("to_unsigned(1634,13)","to_unsigned(2658,13)"),
         ("when region=5 else", """when region=5 else
                   std_logic_vector(to_unsigned(16#200000#/16384,11)) &
                   std_logic_vector(resize(word_index-to_unsigned(98,13),11)) & std_logic_vector(subaddr(2 downto 0)) when region=2 else"""))
    edit(d,"nes_checkpoint_memory.sv",
         ("inout wire [7:0] sx_data","input wire [7:0] sx_data,output wire [7:0] sx_out,output wire sx_drive"),
         ("[12:0]", "[13:0]"),("[5:0] changed_group","[6:0] changed_group"),
         ("[12:7]","[13:7]"),("11:13;","11:14;"),
         ("state_address[24:13]==12'h100","state_address[24:14]==11'h080"),
         ("ppumem_addr[21:13]==9'h100","ppumem_addr[21:14]==8'h80"),
         ("widthad_a(13),.widthad_b(13)","widthad_a(14),.widthad_b(14)"),
         ("numwords_a(8192),.numwords_b(8192)","numwords_a(16384),.numwords_b(16384)"),
         ("mem[0:8191]","mem[0:16383]"),
         ("sx_oe,sx_we,sx_data);","sx_oe,sx_we,sx_data,sx_out,sx_drive);"),
         ("inout wire [7:0] ram_data","input wire [7:0] ram_data, output wire [7:0] dout,output wire drive"),
         ("assign ram_data=driving?held_data:8'bz;","assign dout=held_data;assign drive=driving;"))
    edit(d,"nes_chr_snapshot.sv",
         ("// FF3 uses the upper 8 KiB of the renderer SRAM while the NES profile owns it.",
          "// SRAM 74000..77fff holds the mirror. Battery RAM occupies 78000..7ffff."),
         ("input wire clk, reset,","input wire slot,clk, reset,"),
         ("[5:0] changed_group","[6:0] changed_group"),("[12:0]","[13:0]"),
         ("[5:2]","[6:3]"),("[12:9]","[13:10]"),("[8:0]","[9:0]"),
         ("{6'h3f,bus_addr}","{5'h1d,bus_addr}"),
         ("[17:13]","[17:14]"),("SETUP:begin","SETUP:if(slot)begin"),
         ("assign ready=!reset","assign ready=slot && !reset"))
    # The 8-bit receipt cannot encode a ninth 1 KiB page. Fold each upper
    # page onto its lower peer and use page receipts for both halves.
    f=d/"nes_chr_snapshot.sv"
    s=f.read_text()
    s=s[:s.index(" reg [5:0] group_id;")]+""" wire narrow=1'b0;
 wire [5:0] group_id=0;
 assign frame_unchanged=&clean_pages;
"""+s[s.index(" always @(posedge clk)begin\n  if(reset)begin modified"):]
    f.write_text(s)
    edit(d,"nes_live_joint.sv",
         ("wire native_fill_slot,","wire shadow_slot,native_fill_slot,"),
         (".rom_ready(rom_ready),.rom_request(rom_request)",".rom_ready(rom_ready && !state_sleep),.rom_request(rom_request)"),
         ("[21:13]==9'h100","[21:14]==8'h80"),
         ("wire [12:0] scan_addr;", """wire [18:0] battery_addr;
 wire [7:0] battery_out;
 wire battery_oe,battery_we,battery_drive;
 wire [13:0] scan_addr;"""),
         ("[5:0] changed_group","[6:0] changed_group"),
         (".sx_addr(RAM_ADDR),.sx_oe(RAM_OE),.sx_we(RAM_WE),",
          ".sx_addr(battery_addr),.sx_oe(battery_oe),.sx_we(battery_we),.sx_out(battery_out),.sx_drive(battery_drive),"),
         ("""wire snapshot_we;
 wire [7:0] snapshot_q;
 nes_local_memory_ram #(.AW(13)) mirror(clk,!snapshot_we,snapshot_addr[12:0],sram_data,snapshot_q);""",
          """wire snapshot_we,snapshot_oe;
 // Phase 2 grants one three-clock transfer. SRAM returns to the CPU by
 // phase 6. No grant during scrub, paused checkpoint or battery traffic.
 wire slot=shadow_slot && !battery_drive && memory_ready && !paused && !boot_hold;
 wire mirror=sram_drive || !snapshot_oe;
 assign RAM_ADDR=mirror?snapshot_addr:battery_addr;
 assign RAM_OE=mirror?snapshot_oe:battery_oe;
 assign RAM_WE=mirror?snapshot_we:battery_we;
 assign RAM_DATA=sram_drive?sram_data:battery_drive?battery_out:8'bz;"""),
         ("nes_chr_snapshot snapshot(","nes_chr_snapshot snapshot(.slot(slot),"),
         (".oe_n(),.we_n(snapshot_we)",".oe_n(snapshot_oe),.we_n(snapshot_we)"),
         (".ram_q(snapshot_q)",".ram_q(RAM_DATA)"))


def arm(mode):
    dst=OUT/mode/"link"
    copytree(PRIOR/mode/"link",dst,dirs_exist_ok=True)
    src=dst/"src"
    edit(src,"nes_cartridge_header.h",
         ("if(c->format==NES_20 && !c->submapper && c->pattern_ram==7) {\n    if(c->work_ram==0x90)return 0x86;",
          """if(c->format==NES_20 && !c->submapper) {
    if(c->pattern_ram==8 && c->work_ram==0x90)return 0x80;
    if(c->pattern_ram!=7)return 0;
    if(c->work_ram==0x90)return 0x86;"""))
    # Keep the exact board names but store only one terminator per name.
    f=src/"nes_menu_diagnostic.c"
    code=f.read_text()
    start=code.index("static const char boards")
    stop=code.index("static char nes_board_file",start)
    names="chrrom chrram m10 m190 sx16 m3 m7 m21 m5 m1 sx 191 192 tf tb m4-32 ex5 vrc6 m165 su".split()
    code=code[:start]+'static const char boards[]='+' '.join('"'+n+'\\0"' for n in names)+';\n'+code[stop:]
    f.write_text(code)
    edit(src,"nes_menu_diagnostic.c",
         ("if(index>=sizeof boards/sizeof *boards || !boards[index][0])id=0;\n   else snprintf",
          """if(index>=20)id=0;
   else {
    const char *board=boards;
    while(index--){while(*board++){}}
    snprintf"""),
         ('"m165x" : boards[index]);','"m165x" : board);\n   }'))
    edit(src,"nes_checkpoint_gpio.inc",("(nes_board_id & 0xf7)==0x86","(nes_board_id==0x80 || (nes_board_id & 0xf7)==0x86)"))
    edit(src,"nes_savefile.h",("nes_board_id==0x86 ?","(nes_board_id==0x86 || nes_board_id==0x80) ?"),
         ("static inline unsigned nes_state_bytes","static __attribute__((noinline,unused)) unsigned nes_state_bytes"),
         ("if(nes_board_id==0x86)return 45840u;", "if(nes_board_id==0x80)return 6754u*8;\n    if(nes_board_id==0x86)return 45840u;"))
    # Share the size dispatch across file validation, SPI and boot. Only
    # the payload length is needed, so avoid passing a whole save ID.
    h=src/"nes_savefile.h"
    c=src/"nes_savefile.c"
    text=h.read_text()
    i=text.index("static __attribute__((noinline,unused)) unsigned nes_state_bytes")
    j=text.index("int nes_savefile_available",i)
    decl="unsigned nes_state_size(uint32_t bytes)"
    c.write_text(c.read_text()+"\n"+decl+text[text.index("{",i):j].replace("id.rom_bytes","bytes"))
    h.write_text(text[:i]+decl+";\n#define nes_state_bytes(id) nes_state_size((id).rom_bytes)\n"+text[j:])
    ids=(0x7d,0x80,0x82,*range(0x84,0x89),0x8a,0x8e,0x8f)
    mask=sum(1<<(i-0x7c) for i in ids)
    f=src/"nes_mmc479.h"
    s=f.read_text().replace("0xf5fceu","0xf5fdeu")
    first=s.index("#define NES_PATTERN_RAM")
    f.write_text(s[:first]+f"""static __attribute__((noinline,unused)) int nes_pattern_ram(void){{
 unsigned index=nes_board_id-0x7cu;
 return index<20 && (({mask:#x}u >> index)&1u);
}}
#define NES_PATTERN_RAM nes_pattern_ram()
"""+s[s.index("\n",first):])
    (src/"nes_h1_stm32.c").touch()
    if mode=="debug":
        for f in ("nes_checkpoint112.c","nes_menu_diagnostic.c"):
            edit(src,f,("debug1089","debug1090"))
        edit(src,"nes_checkpoint112.c",("DEBUG1089","DEBUG1090"))
        edit(src,"nes_budget210.c",("edition=1089","edition=1090"))


if __name__=="__main__":
    import sys
    for name in sys.argv[1:] or ["board","debug","release"]:
        board() if name=="board" else arm(name)
