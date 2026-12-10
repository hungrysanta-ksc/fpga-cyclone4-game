"""Expand the routed MMC3 CHR-ROM profile to 256 KiB PRG and 128 KiB CHR."""
from shutil import copytree
from prepare_compat1070 import OUT as PREVIOUS
from prepare_compat1069 import OUT as TETRIS, edit

OUT = PREVIOUS.parent / "nes-compat1071"
LICKLE = ("Seirei Densetsu Lickle (K).nes", 0x6a79506a)
TENCHI = ("Tenchi o Kurau (Rev 1) (J-K_v1.12_261123).nes", 0xa650a46c)


def prepare_sxrom():
    from prepare_sxrom1065 import BOARD
    from prepare_zelda_title1065 import apply
    sxrom = OUT / "board-sx"
    copytree(BOARD, sxrom, dirs_exist_ok=True)
    apply(sxrom)
    # Each scanline carries its own fine Y. Reuse the preceding 33 words
    # when every tile and attribute matched, including across a fine-Y wrap.
    edit(sxrom, "nes_native_compact181.sv",
         ("different || !previous_valid || row_fine==0 || row_fine!=last_fine+3'd1", "different || !previous_valid"),
         ("row_fine,last_fine;", "row_fine;"),
         ("row_fine<=0;last_fine<=0;", "row_fine<=0;"),
         ("last_fine<=row_fine;", ""))
    # Left-edge bits have no effect when both rendered layers are disabled.
    # The raster still requires a uniform backdrop before admitting a blank row.
    edit(sxrom, "nes_native_raster181.sv", ("line_mask==0 &&", "(line_mask & 8'hf9)==0 &&"),
         ("{2{line_mask[1]}}", "{2{line_mask[3] && line_mask[1]}}"),
         ("display_mask!=0 &&", "(display_mask & 8'hf9)!=0 &&"))



def prepare():
    prepare_sxrom()
    board = OUT/"board"
    copytree(TETRIS/"board-4",board,dirs_exist_ok=True)
    for file in ("nes_rom_loader.sv","nes_rom_boot.sv","nes_source_epoch207.sv"):
        edit(board,file,("20'h40000","20'h60000"))
    edit(board,"nes_rom_loader.sv",("loaded_bytes[17]?","loaded_bytes[18]?"))
    edit(board,"nes_rom_boot.sv",("check_address[17] ?","check_address[18] ?"),
         ("{2'b0,raw_check_address[21],raw_check_address[16:0]}",
          "{1'b0,raw_check_address[21],raw_check_address[17:0]}"))
    edit(board,"cart_nrom.sv",("mp[20:0] & 21'h1ffff","mp[20:0] & 21'h3ffff"))
    edit(board,"nes_probe.sv",(".prg_mask(21'h01ffff)",".prg_mask(21'h03ffff)"))
    edit(board,"nes_rom_service.sv",("cpumem_addr<25'h20000","cpumem_addr<25'h40000"))
    edit(board,"nes_rom_spi.sv",("snapshot<={8'h89","snapshot<={8'h8b"))
    for mode in ("debug","release"):
        link=OUT/mode/"link"
        copytree(PREVIOUS/mode/"link",link,dirs_exist_ok=True)
        src=link/"src"
        edit(src,"nes_cartridge_header.h",(" if(c->format==NES_20) {",""" if(c->mapper==4 && c->wiring==1 && c->prg_size==262144 && c->chr_size==131072 &&
    ((c->format==NES_INES && c->work_ram<=1) ||
     (c->format==NES_20 && !c->submapper && !c->pattern_ram && (c->work_ram==0 || c->work_ram==7)))) return 0x8b;
 if(c->format==NES_20) {"""))
        edit(src,"nes_menu_diagnostic.c",('[0x8a-0x7c]="/sd2snes/nes-tb.bi3",','''[0x8a-0x7c]="/sd2snes/nes-tb.bi3",
 [0x8b-0x7c]="/sd2snes/nes-m4-32.bi3",'''))
        edit(src,"nes_planner211.c",("  prior_fine=fy;","""  /* SXROM can return the same checked map for successive tile rows.
   * With identity fine rows the same eight SNES rows represent both. */
  if(nes_board_id==0x86 && !s->counts[3] && prior_fine==7 && fy==0 &&
     g==(s->rows[y-1]>>3) && e==bank[groups-1] &&
     column225(s->raster[y])==column225(s->raster[first[groups-1]]))split=false;
  prior_fine=fy;"""))
        if mode=="debug":
            for name in ("nes_menu_diagnostic.c","nes_checkpoint112.c"):
                edit(src,name,("debug1070","debug1071"))
            edit(src,"nes_checkpoint112.c",("DEBUG1069 seq","DEBUG1071 seq"))
            edit(src,"nes_budget210.c",("movement->edition=1069","movement->edition=1071"))

if __name__=="__main__":prepare()
