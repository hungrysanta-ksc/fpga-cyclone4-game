"""Keep the two physical plane sources of SH2 latch tiles in one map descriptor."""
from shutil import copytree

from prepare_nes_kirby1023 import edit
from prepare_sh21081 import OUT as BASE

OUT = BASE.with_name('nes-fire1082')


def board():
    d = OUT / 'board'
    copytree(BASE / 'board', d, dirs_exist_ok=True)
    edit(d, 'nes_native_compact181.sv',
         (' wire [15:0] cell_value={attribute[1:0],tile};', ''),
         (' wire [12:0] cell_index=', ''' // $xFD0..7 selects another CHR page after the low plane has been read.
 // Addresses below tag $2100 are physical. Tags $3000..3fff record the
 // two 4 KiB pages of an FD tile without spending an exception per scanline.
 wire paired_fd=cross_tile && low_fine==fine && low_tile[7:0]==8'hfd && tile[7:0]==8'hfd;
 wire [13:0] cell_tag=paired_fd ? {2'b11,low_tile[13:8],tile[13:8]} : tile;
 wire [15:0] cell_value={attribute[1:0],cell_tag};
 wire [12:0] cell_index='''),
         # If fine Y differs from the row, the original exception already
         # holds the physical low-plane tag. The map supplies the high plane.
         ('fine!=row_fine) || mixed_planes)', 'fine!=row_fine) || (mixed_planes && !paired_fd))'))
    edit(d, 'nes_source_tile192.sv',
         (' wire ram_selected=', ''' wire [17:0] tile_address;
 // Keep the logical request identity through completion. Check the physical
 // response against the selected plane's address before reporting that identity.
 assign chr_addr=tile_address[17:16]==2'b11
     ? {tile_address[3]?tile_address[9:4]:tile_address[15:10],8'hfd,tile_address[3:0]}
     : tile_address;
 wire ram_selected='''),
         ('.mem_address(chr_addr)', '.mem_address(tile_address)'),
         ('.response_address(chr_addr)', '.response_address(tile_address)'))
    edit(d, 'nes_live_joint.sv',
         ('.rom_ready(rom_ready),.rom_request(rom_request)',
          '''// A file word can change the stopped CPU/PPU address. Do not issue a new
 // game read for that transient address while the state walker owns the bus.
 // Replies to reads already accepted still reach the original tag checks.
 .rom_ready(rom_ready && !state_sleep),.rom_request(rom_request)'''))
    return d


if __name__ == '__main__':
    board()
