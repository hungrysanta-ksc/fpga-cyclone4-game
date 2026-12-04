"""Extend mapper 165 to 256 KiB CHR ROM with a checked six-page constant tail."""
from shutil import copytree
from prepare_cart1088 import OUT as PREVIOUS, ROOT, edit
from prepare_sh21084 import OUT as FIRE

OUT = PREVIOUS.with_name("nes-cart1089")


def board():
    d = OUT/"board"
    copytree(FIRE/"board", d, dirs_exist_ok=True)
    for name in ("nes_rom_boot.sv","nes_rom_loader.sv","nes_source_epoch207.sv"):
        edit(d,name,("20'ha0000","20'hc0000"))
    edit(d,"nes_rom_loader.sv",("12'h9ff","12'hbff"))
    edit(d,"nes_probe.sv",("20'h1ffff","20'h3ffff"))
    edit(d,"cart_nrom.sv",
         ("assign game148_chr_offset={1'b0,(hint_page==0),hint_page[6:2],", """// Zero selects the writable page. Registers 1..3 still select ROM 0.
 // ARM checks that the final six ROM pages are filled with the same byte.
 function automatic [5:0] sh2_page(input [7:0] v);
   sh2_page=(v==0) ? 6'd59 : ((v[7:2]>=58) ? 6'd58 : v[7:2]);
 endfunction
assign game148_chr_offset={1'b0,sh2_page(hint_page),"""),
         ("{4'h8,chr_ram_cs,live_page[6:2],","{4'h8,sh2_page(live_page),"))
    edit(d,"nes_live_joint.sv",("10'h220","10'h23b"),("18'h20000)","18'h3b000)"))
    edit(d,"nes_checkpoint_memory.sv",("10'h220","10'h23b"))
    edit(d,"nes_rom_service.sv",("22'h220000","22'h23b000"))
    edit(d,"rtl/nes.v",("(bg_pattern_read && !ppumem_addr[17])","bg_pattern_read"))
    edit(d,"nes_native_compact181.sv",
         ("Addresses below tag $2100 are physical. Tags $3000..3fff record the",
          "Tags below $3c00 are physical. Tags $3c00..3fff record the"),
         ("wire paired_fd=cross_tile &&", """// Only the low-plane page is restricted. All other splits use
 // the original, independently checked exception stream.
 wire paired_fd=cross_tile && low_tile[13:12]==2'b01 &&"""),
         ("{2'b11,low_tile[13:8],tile[13:8]}","{4'hf,low_tile[11:8],tile[13:8]}"))
    edit(d,"nes_source_tile192.sv",
         ("0x21ffff","0x23afff"),
         ("tile_address[17:16]==2'b11","tile_address[17:14]==4'hf"),
         ("tile_address[9:4]:tile_address[15:10]","tile_address[9:4]:{2'b01,tile_address[13:10]}"),
         ("6'h20)","6'h3b)"))


def arm(mode):
    dst=OUT/mode/"link"
    copytree(PREVIOUS/mode/"link",dst,dirs_exist_ok=True)
    src=dst/"src"
    edit(src,"nes_cartridge_header.h",
         ("if(c->mapper==165 && c->chr_size==131072)",
          "if(c->mapper==165 && (c->chr_size==131072 || c->chr_size==262144))"))
    edit(src,"nes_menu_diagnostic.c",
         ('"/sd2snes/nes-%s.bi3",boards[index]', '"/sd2snes/nes-%s.bi3",id==0x8e && nes_cart_bytes==0xc0000 ? "m165x" : boards[index]'))
    if mode=="debug":
        name,offset,buf,fail="nes_h1_stm32.c","offset","buffer","cleanup"
        start="total=NES_CART_BYTES;\n crc=load_crc(crc,header,16);"
    else:
        name,offset,buf,fail="nes_retail_preload1054.inc","off","block","closed"
        start="const uint32_t total=NES_CART_BYTES;"
    read=f"if(!load_read(&file,{buf},sizeof({buf}),r))goto {fail};"
    if mode=="release":
        read=read.replace("sizeof(block)","sizeof block")
    file=src/name
    code=file.read_text()
    pos=code.index(read,code.index(start))+len(read)
    code=code[:pos]+f"""
  if(nes_board_id==0x8e && {offset}>=0xba000u){{
   if({offset}==0xba000u)fill={buf}[0];
   for(unsigned i=0;i<sizeof({buf});i++)
    if({buf}[i]!=fill){{r->result=NES_MCU_LOAD_HEADER;goto {fail};}}
  }}"""+code[pos:]
    file.write_text(code.replace(start,start+"\n uint8_t fill=0;"))
    (src/"nes_h1_stm32.c").touch()
    if mode=="debug":
        for f in ("nes_checkpoint112.c","nes_menu_diagnostic.c"):
            edit(src,f,("debug1088","debug1089"))
        edit(src,"nes_checkpoint112.c",("DEBUG1088","DEBUG1089"))
        edit(src,"nes_budget210.c",("edition=1088","edition=1089"))


if __name__=="__main__":
    import sys
    for name in sys.argv[1:] or ["board","debug","release"]:
        board() if name=="board" else arm(name)
