"""Build the mixed boards with a single owner for each outstanding tile read."""
from shutil import copytree
from prepare_mixed_shadow1067 import prepare, OUT as PREVIOUS
from prepare_nes_kirby1023 import edit

OUT = PREVIOUS.parent / "nes-mixed1068"


def board(mapper):
    source = PREVIOUS / f"shadow-{mapper}"
    if not source.is_dir():
        prepare(mapper)
    dst = OUT / f"board-{mapper}"
    copytree(source, dst, dirs_exist_ok=True)
    # While active, the decoder holds the plan and the tile holds the row index.
    # STOP releases that plan immediately. Drain the physical reader but never
    # compare a discarded reply against a new plan or deliver it to the CPU.
    edit(dst, "nes_native_arbiter165.sv",
         ("if(mem_error || mem_response_address!=expected_address)fault<=1;",
          "if(mem_error || ((!discard && !fill_abort) && mem_response_address!=expected_address))fault<=1;"))
    edit(dst, "nes_source_tile192.sv",
         ("nes_native_arbiter165 arbiter(", "nes_native_arbiter165 #(.SOURCE_HOLDS_KEY(1)) arbiter("),
         ("assign chr_req=", """// Compare each responder locally, before the common 8-bit data mux.
 wire wrong_rom_key = rom_reply_address != {4'h8,chr_addr};
 wire wrong_ram_key = chr_reply_addr != chr_addr || chr_reply_gen != chr_gen;
 wire bad_reply = (rom_reply && (rom_error || wrong_rom_key || ram_selected)) ||
                  (chr_reply && (chr_error || wrong_ram_key || !ram_selected));
 assign chr_req="""),
         (".mem_error(chr_reply ? chr_error : (rom_error || rom_reply_address[21:18]!=4'h8)),.response_address(chr_reply ? chr_reply_addr : rom_reply_address[17:0]),",
          ".mem_error(bad_reply),.response_address(chr_addr),"),
         (".response_generation(chr_reply ? chr_reply_gen : rom_reply_gen)", ".response_generation(chr_gen)"))
    # For a successful RAM read, the independent snapshot owner and the upper
    # address bits are already known. Capture only the addressed byte index.
    edit(dst, "nes_chr_snapshot.sv",
         ("output reg [17:0] reply_addr,output reg [15:0] reply_gen", "output wire [17:0] reply_addr,output wire [15:0] reply_gen"),
         ("reg [15:0] owner;", """reg [15:0] owner;
 reg [WIDTH-1:0] read_index;
 assign reply_addr = BASE | read_index;
 assign reply_gen = owner;"""),
         ("reply_addr<=0;reply_gen<=0;", "read_index<=0;"),
         ("if(accept)begin reply_addr<=read_addr;reply_gen<=read_gen;end",
          "if(accept)read_index<=read_addr[WIDTH-1:0];"))
    return dst


def lanes(mapper):
    source = board(mapper)
    dst = OUT / f"lanes-{mapper}"
    copytree(source, dst, dirs_exist_ok=True)
    # Each descriptor field has a fixed lane. The old variable bit shifts
    # multiplied the byte index by 14 or 3 to select those same fields.
    edit(dst, "nes_tile205.sv",
         (" wire [13:0] source_tag=", """ wire [13:0] alt_lane[0:7];
 wire [2:0] row_lane[0:15];
 genvar lane;
 generate
 for(lane=0;lane<8;lane=lane+1)begin: desc_tag
   assign alt_lane[lane]=alt_tags[14*lane+:14];
 end
 for(lane=0;lane<16;lane=lane+1)begin: desc_row
   assign row_lane[lane]=rows[3*lane+:3];
 end
 endgenerate
 wire [13:0] source_tag="""),
         ("(alt_tags>>(index[3:1]*14))","alt_lane[index[3:1]]"),
         ("rows>>(index[3:0]*3)", "row_lane[index[3:0]]"))
    return dst


if __name__=="__main__":
    for mapper in (191,192):
        lanes(mapper)
