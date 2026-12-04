"""Generate the Waixing SH2 board using the fitted 4 KiB mixed-CHR MMC3 board."""
from shutil import copytree

from prepare_compat1070 import OUT as PRIOR
from prepare_nes_kirby1023 import edit

OUT = PRIOR.parent / 'nes-fire1081'


def board():
    d = OUT / 'board'
    copytree(PRIOR / 'board-192', d, dirs_exist_ok=True)
    for name in ('nes_rom_boot.sv', 'nes_rom_loader.sv', 'nes_source_epoch207.sv'):
        edit(d, name, ("20'hc0000", "20'ha0000"))
    edit(d, 'nes_rom_loader.sv', ("12'hbff", "12'h9ff"))
    edit(d, 'nes_rom_spi.sv', ("snapshot<={8'h88", "snapshot<={8'h8e"))
    edit(d, 'nes_probe.sv', ("64'h80c0","64'h80a5"), ("20'h3ffff","20'h1ffff"))
    # The renderer has 14-bit tile tags. ROM wraps at 128 KiB, allowing a
    # separate, continuous RAM window without overlapping physical ROM bank 0.
    edit(d, 'nes_live_joint.sv', ("10'h202", "10'h220"), ("18'h2000)", "18'h20000)"))
    edit(d, 'nes_source_tile192.sv', ("6'h2)", "6'h20)"))
    edit(d, 'nes_checkpoint_memory.sv', ("ppumem_addr[21:12]==10'h202", "ppumem_addr[21:12]==10'h220"))
    edit(d, 'nes_rom_service.sv',
         ("22'h240000 && !(ppumem_addr[21:12]==10'h202)", "22'h220000"),
         ("22'h240000 && !(ppu_prefetch_address[21:12]==10'h202)", "22'h220000"))
    edit(d / 'rtl', 'nes.v',
         ('cart_top multi_mapper (', '''cart_top multi_mapper (
 .ppu_access_end(ppu_ce && !freeze_clocks && (chr_read || chr_write || !render_ena)),'''))
    edit(d, 'cart_nrom.sv',
         ('module cart_top(', 'module cart_top(input wire ppu_access_end,'),
         ('.flags(32\'d192)', ".flags(32'd165)"),
         ('MMC3 mapper(', 'MMC3 mapper(.ppu_access_end(ppu_access_end),'),
         ('module MMC3 (', 'module MMC3 (input wire ppu_access_end,'),
         ('reg chr_a12_invert;', 'reg [1:0] sh2_latch;\nreg chr_a12_invert;'),
         ("{chr_bank_0, chr_bank_1} <= 16'h0001;", "{chr_bank_0, chr_bank_1} <= 16'h0002;\n    sh2_latch<=2'b00;"),
         ('SSREG_INDEX_MAP3: begin\n          m268_reg', 'SSREG_INDEX_MAP3: begin\n          sh2_latch<=SaveStateBus_Din[51:50];\n          m268_reg'),
         ("end else begin\n\tif (ce) begin // M2", """end else begin
    if (ppu_access_end && !paused && !chr_ain[13]) begin
        case (chr_ain[11:3])
          9'h1fa: sh2_latch[chr_ain[12]] <= 1'b0;  // $xFD0..$xFD7
          9'h1fd: sh2_latch[chr_ain[12]] <= 1'b1;  // $xFE8..$xFEF
          default: ;
        endcase
    end
\tif (ce) begin // M2"""),
         ("{chr_bank_0,chr_bank_0_0} <= {1'b0,prg_din}", "chr_bank_0 <= prg_din"),
         ("{chr_bank_1,chr_bank_1_0} <= {1'b0,prg_din}", "chr_bank_1 <= prg_din"))
    cart = d / 'cart_nrom.sv'
    s = cart.read_text()
    start = s.index('assign SS_MAP3_BACK[ 7: 0]')
    end = s.index('\n', s.index('assign SS_MAP3_BACK[63:50]', start))
    s = s[:start] + "assign SS_MAP3_BACK={12'd0,sh2_latch,50'd0};" + s[end:]
    start = s.index('wire invert158=')
    end = s.index('// Read from mapper', start)
    s = s[:start] + '''
// A PPU trigger consumes the currently selected page. Its sampled latch
// applies to the following fetch. Speculative addresses never clock it.
wire [7:0] low_page = sh2_latch[0] ? chr_bank_1 : chr_bank_0;
wire [7:0] high_page = sh2_latch[1] ? chr_bank_4 : chr_bank_2;
wire [7:0] live_page = chr_ain[12] ? high_page : low_page;
wire [2:0] hint_reg = game148_hint_logic[12] ? (sh2_latch[1] ? 3'd4 : 3'd2)
                                             : {2'b00,sh2_latch[0]};
wire [7:0] hint_page=(preview158 && prg_ain[0] && bank_select==hint_reg)
                     ? prg_din : (game148_hint_logic[12] ? high_page : low_page);
assign game148_chr_offset={1'b0,(hint_page==0),hint_page[6:2],game148_hint_logic[11:0]};

''' + s[end:]
    start = s.index('assign chr_ram_cs =')
    end = s.index('// Waixing FS303', start)
    s = s[:start] + '''assign chr_ram_cs=(live_page==0);
assign chr_allow=chr_ram_cs;
assign chr_aout={4'h8,chr_ram_cs,live_page[6:2],chr_ain[11:0]};

''' + s[end:]
    cart.write_bytes(s.encode())
    return d


if __name__=='__main__':
    board()
