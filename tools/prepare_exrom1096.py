"""Build one 1 MiB CHR-ROM board for both supported PRG sizes."""
from shutil import copytree,copyfile
from prepare_exrom1094 import SRC,ROOT,OUT as CAP,PRIOR as TILES
from prepare_exrom1086 import cartridge

OUT=SRC.parent.with_name("nes-cart1096")
BOARD=OUT/"ex5w"


def edit(file,*changes):
    s=file.read_text()
    for a,b in changes:
        assert a in s,(file.name,a)
        s=s.replace(a,b)
    file.write_text(s,newline="\n")


def board():
    copytree(SRC,BOARD,dirs_exist_ok=True)
    def patch(name,*changes):edit(BOARD/(name+".sv"),*changes)
    for d,mods in [(CAP,"nes_native_planes165 nes_native_frame201 nes_native_compact181 nes_native_export203"),
                   (TILES,"nes_e9_scan914 nes_plan_batch206 nes_tile205 nes_source_tile192")]:
        for n in mods.split():copyfile(d/(n+".sv"),BOARD/(n+".sv"))
    copyfile(ROOT/"rtl/nes_exrom_voyage1073.sv",BOARD/"nes_exrom_voyage1073.sv")
    # One 8 KiB WRAM chip. Do not expose the second Voyage save bank.
    (BOARD/"cart_nrom.sv").write_text(cartridge().replace("work_chip,prg_ain[12:0]","1'b0,prg_ain[12:0]"))
    # A completed 2 MiB transfer needs bit 21 even though the last file
    # address is 0x1fffff. The existing 24-bit SPI fields are sufficient.
    for m in ("nes_rom_spi","nes_rom_boot","nes_spi_boot","nes_source_epoch207","nes_rom_loader","nes_live_joint"):
        patch(m,("[20:0]","[21:0]"))
    patch("nes_rom_spi",
          ("output reg load_begin,load_chr32,","output reg short_prg,load_begin,load_chr32,"),
          ("load_chr32<=0;","load_chr32<=0;short_prg<=0;"),
          ("load_chr32<=pending_arg[0];","begin load_chr32<=pending_arg[0];short_prg<=pending_arg[2];end"),
          ("arg!=2 && arg!=3","(arg&8'hfa)!=2"),
          ("[19:9]","[21:9]"),("3'd0,check_next","2'd0,check_next"),
          ("3'd0,loaded_bytes","2'd0,loaded_bytes"),("loaded_bytes[20:12]","loaded_bytes[21:12]"),
          ("8'h8c,flags","8'h90,flags"),
          ("check_next[20]<=","check_next[21]<=check_next[21] ^ (next_carry8 && (&check_next[20:8]));\n        check_next[20]<="))
    patch("nes_spi_boot",("wire load_begin,load_chr32","wire short_prg,load_begin,load_chr32"),
          (".load_chr32(load_chr32)",".short_prg(short_prg),.load_chr32(load_chr32)"),
          ("content_lifetime(","content_lifetime(.short_prg(rom_chr32),"))
    patch("nes_source_epoch207",("input wire loaded,","input wire short_prg,loaded,"),
          ("loaded_bytes!=21'h140000","loaded_bytes!=(short_prg?22'h180000:22'h200000)"))
    patch("nes_rom_loader",
          ("input wire load_begin,","input wire short_prg,load_begin,"),
          ("wire [21:0] total=21'h140000;","wire [21:0] total=short_prg ? 22'h180000 : 22'h200000;"),
          ("accepted_load_begin)begin ;chr32<=1'b0;","accepted_load_begin)begin ;chr32<=short_prg;"),
          ("wire [21:0] byte_address={loaded_bytes[20],1'b0,loaded_bytes[19:0]};",
           """wire pattern=loaded_bytes[20] || (chr32 && loaded_bytes[19]);
 wire [21:0] byte_address={pattern,1'b0,loaded_bytes[19]^(chr32 && pattern),loaded_bytes[18:0]};"""),
          ("loaded_bytes[20]?byte_address","pattern?byte_address"),
          ("loaded_bytes[20]<=","loaded_bytes[21]<=loaded_bytes[21] ^ (low_full && (&loaded_bytes[20:8]));\n    loaded_bytes[20]<="),
          ("loaded_bytes[20:8]==13'h13ff","loaded_bytes[20:8]==(chr32?13'h17ff:13'h1fff)"))
    patch("nes_rom_boot",("input wire load_begin,","input wire short_prg,load_begin,"),
          (".load_chr32(load_chr32)",".short_prg(short_prg),.load_chr32(load_chr32)"),
          ("a[21:18]==4'h8","a[21:20]==2'b10"),
          ("check_address < 21'h140000","!check_address[21] && !(rom_chr32 && (&check_address[20:19]))"),
          ("wire [21:0] physical_check_address={check_address[20],1'b0,check_address[19:0]};",
           """wire pattern=check_address[20] || (rom_chr32 && check_address[19]);
 wire [21:0] physical_check_address={pattern,1'b0,check_address[19]^(rom_chr32 && pattern),check_address[18:0]};"""),
          ("{raw_check_address[21],raw_check_address[19:0]}","{raw_check_address[20] || (rom_chr32 && !raw_check_address[21] && raw_check_address[19]),raw_check_address[21] && (!rom_chr32 || raw_check_address[19]),raw_check_address[19]^(rom_chr32 && raw_check_address[21]),raw_check_address[18:0]}"))
    # Export203 always sends three 18-bit map cells as one control record.
    # This board has no kind-0 cells. Fail closed on a legacy source.
    spi=BOARD/"nes_native_spi165.sv"
    s=spi.read_text()
    def replace_span(start,end,body):
        nonlocal s
        i=s.index(start)
        s=s[:i]+body+s[s.index(end,i):]
    replace_span(" wire raw_load"," (* async_reg", """ assign record_ready=!reset&&!sealed&&!encoding&&used<=244;
""")
    replace_span(" wire transform"," reg [7:0] shift", """ wire available=sealed;
 wire [8:0] public_size=used;
 wire [15:0] public_crc=block_crc;
 wire [15:0] folded=crc16(block_crc,pack_byte);
 always @(posedge clk)begin
  if(!reset && write_serial)buffer[used[7:0]]<=pack_byte;
  else read_byte<=buffer[cursor[7:0]];
 end
""")
    replace_span("   if(take_cell)","     if(used==0)", """   if(record_valid&&record_ready)begin
     if(record_data[95:93]==0)fault<=1;
""")
    replace_span("   end else if(raw_load)","   if(encoding)","   end\n")
    replace_span("cell_tail<=0;","terminal<=0;","")
    s=s.replace("cells<=0;","").replace(" reg [15:0] map_generation;","").replace("buffer[0:511]","buffer[0:255]")
    spi.write_text(s,newline="\n")
    patch("nes_rom_service",("[17:0]","[19:0]"),("22'h240000","22'h300000"),
          ("{2'b0,(use_prefetch ? ppu_prefetch_address[19:0] : ppumem_addr[19:0])}","(use_prefetch ? ppu_prefetch_address[19:0] : ppumem_addr[19:0])"))
    patch("nes_live_joint",("[17:0]","[19:0]"),("[21:18]==4'h8","[21:20]==2'b10"),
          (".cpumem_addr(cpumem_addr),.cpumem_read(cpumem_read),.cpu_sample(rom_cpu_sample)",
           ".cpumem_addr({cpumem_addr[24:20],cpumem_addr[19] && !prg_half[1],cpumem_addr[18:0]}),.cpumem_read(cpumem_read),.cpu_sample(rom_cpu_sample)"),
          ("wire chr_32k;", """wire chr_32k;
 // Stable from BEGIN until after STOP. Sample even during NES reset.
 (* async_reg="true", preserve *) reg [1:0] prg_half;
 always @(posedge clk) prg_half<={prg_half[0],chr_32k};"""))
    edit(BOARD/"rtl/nes.v",("ppumem_addr[21:18]==4'h8","ppumem_addr[21:20]==2'b10"))
    # BEGIN is followed by END and START (64 SPI bits each). The stable
    # mode crosses into a two-stage NES synchronizer while held in reset.
    # Bound only the asynchronous first hop to two memory cycles.
    with (BOARD/"board.sdc").open("a",newline="\n") as sdc:
        sdc.write("""
set src1096 [cdc181_exact {nes_live_joint:core|nes_spi_boot:loader_boot|nes_rom_boot:boot|nes_rom_loader:loader|chr32}]
set dst1096 [cdc181_exact {nes_live_joint:core|prg_half[0]}]
set_max_delay 11.904 -from $src1096 -to $dst1096
set_false_path -hold -from $src1096 -to $dst1096
""")
    patch("nes_direct206",("[17:0]","[19:0]"),("[13:0]","[15:0]"),("[111:0]","[127:0]"))
    patch("nes_chr_cache611",("[17:0]","[19:0]"),("[13:0] last_tile","[15:0] last_tile"),
          ("[17:4]","[19:4]"),("[21:18]==4'h8","[21:20]==2'b10"))
    patch("nes_obj_capture611",("[17:0]","[19:0]"),("[23:0]","[25:0]"),("entry[23]","entry[25]"),
          ("entry[22:16]","entry[24:16]"),("[6:0] tag;","[8:0] tag;"),
          ("wr_addr[17:11],mask","wr_addr[19:11],mask"),("==wr_addr[17:11]","==wr_addr[19:11]"),
          ("tag<=query_address[17:11]","tag<=query_address[19:11]"))
    patch("nes_e9_rows914",("[13:0]","[15:0]"),("WIDTH=31-LOW","WIDTH=33-LOW"),("[17:4+LOW]","[19:4+LOW]"),
          ("[13:LOW]","[15:LOW]"),("4'h8,","2'b10,"),("[9:0] page952","[11:0] page952"),
          ("[13:4]","[15:4]"),("10'h3ff","12'hfff"),("page952<=page_base963[10:1]","page952<={2'b0,page_base963[10:1]}"))


if __name__=="__main__":board()
