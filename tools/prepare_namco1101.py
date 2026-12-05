"""Keep the physical game reader drained for N163 state transactions."""
from shutil import copytree
from prepare_namco1099 import BOARD as ORIGINAL
from test_namco1100 import OUT as PRIOR
from prepare_jump1098 import edit

OUT=PRIOR.with_name("nes-cart1101")
BOARD=OUT/"n163"

def prepare():
    copytree(ORIGINAL,BOARD,dirs_exist_ok=True)
    edit(BOARD/"nes_live_joint.sv",
         (".rom_ready(rom_ready),.rom_request(rom_request)",
          """// A partial restore exposes temporary game addresses. Do not issue
 // new requests while the checkpoint port owns the drained game bus.
 .rom_ready(rom_ready && !state_sleep),.rom_request(rom_request)"""))
    # Clock CRC-8 with each sampled MOSI bit of the six protected bytes.
    spi=BOARD/"nes_rom_spi.sv"
    text=spi.read_text()
    edit(spi,(text[text.index(" function automatic [7:0] crc_byte"):text.index(" wire [7:0] incoming")],""),
         ("     if(byte_count<6)crc<=crc_byte(crc,incoming);",""),
         ("    shift<=incoming;bit_count<=bit_count+1'b1;","""    shift<=incoming;bit_count<=bit_count+1'b1;
    if(byte_count<6)crc<={crc[6:0],1'b0} ^ ((crc[7]^mosi_sync[1]) ? 8'h07 : 8'h00);"""))
    edit(BOARD/"nes_rom_boot.sv",
         ("check_address < (short_prg ? 21'h40000 : 21'h80000)",
          "!(|check_address[20:19]) && !(short_prg && check_address[18])"))
    for mode in ("debug","release"):
        link=OUT/mode/"link"
        copytree(PRIOR/mode/"link",link,dirs_exist_ok=True)
        if mode=="debug":
            src=link/"src"
            for name in ("nes_menu_diagnostic.c","nes_checkpoint112.c"):
                edit(src/name,("debug1100","debug1101"))
            edit(src/"nes_checkpoint112.c",("DEBUG1100","DEBUG1101"))
            edit(src/"nes_budget210.c",("edition=1100","edition=1101"))
            for f in src.glob("nes_*.c"):f.touch()

if __name__=="__main__":prepare()
