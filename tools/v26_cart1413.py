# SPDX-License-Identifier: MIT
"""VRC6b 256+256 KiB with the 8 KiB cartridge RAM and the VRC6 audio/state ABI."""
from pathlib import Path
import shutil
import sys
from prepare_boards1355 import single_load_epoch

PROBES = Path(__file__).resolve().parents[2] / 'probes'
OUT = PROBES / 'nes-window1413'
PRIOR = PROBES / 'nes-cart1092/route-vrc6/inputs'


def change(folder, file, *patches):
    path = folder / file
    text = path.read_text()
    for old, new, *count in patches:
        assert text.count(old) == (count[0] if count else 1), (file, old, text.count(old))
        text = text.replace(old, new)
    path.write_bytes(text.encode())


def prepare(dest):
    shutil.copytree(PRIOR, dest)
    change(dest, 'board.qsf', ('NUM_PARALLEL_PROCESSORS 4', 'NUM_PARALLEL_PROCESSORS 2'))
    # x000..x003 address wiring affects audio, CHR writes, IRQ and the lookahead.
    # x003 is the mode register on both boards, so the PPU change detector stays.
    change(dest, 'cart_nrom.sv',
           ('VRC6a, direct A0/A1 wiring, 256 KiB PRG and 128 KiB CHR.',
            'VRC6b, crossed A0/A1 wiring, 256 KiB PRG and 256 KiB CHR.'),
           ('wire [1:0] port=cpu[1:0];', 'wire [1:0] port={cpu[0],cpu[1]};'),
           ('[6:0] pages', '[7:0] pages'), ('[6:0] translate', '[7:0] translate'),
           ('[6:0] value', '[7:0] value'), ('[6:0] mapped', '[7:0] mapped'),
           ('data[6:0]', 'data', 2), ("{1'b0,mapped,", '{mapped,'),
           ("{1'b0,translate(", '{translate('), ('[k*8 +: 7]', '[k*8 +: 8]'),
           ("{1'b0,pages[state_lane]}", 'pages[state_lane]'))
    change(dest, 'nes_probe.sv', ("64'h0018", "64'h001a"))
    for name in ['rom_boot', 'rom_loader', 'source_epoch207']:
        change(dest, 'nes_'+name+'.sv', ("20'h60000", "20'h80000"))
    change(dest, 'nes_rom_spi.sv', ("8'h8d,flags", "8'hc0,flags", 2),
           ('reg [7:0] pending_arg;', '''reg [7:0] pending_arg;
 // A slot STOP reuses this verified image. A second ROM requires cold configuration.
 reg v26_bound;
 always @(posedge mem_clk or posedge reset)
   if(reset)v26_bound<=0;
   else if(load_begin)v26_bound<=1;'''),
           ('(arg!=2 && arg!=3)', '(v26_bound || (arg!=2 && arg!=3))'))
    single_load_epoch(dest, vrc_comment=False)
    change(dest, 'nes_source_epoch207.sv',
           ('exactly256KiB PRG+128KiB CHR-ROM, including its32KiB\n // mirror mode.',
            'exactly 256 KiB PRG + 256 KiB CHR-ROM.'))
    # While the checkpoint walker holds the paused CPU and PPU, reuse
    # the inactive CHR lookahead port to read the eight bank bytes.
    change(dest, 'cart_nrom.sv',
           ('cartridge(.nt_internal', 'cartridge(.checkpoint(Savestate_MAPRAMactive),.nt_internal'),
           ('module vrc6a1078(input wire clk', 'module vrc6a1078(input wire checkpoint,clk'),
           ('     value=(preview', '''     if(preview && checkpoint)begin
       slot=state_lane;force_low=0;paired=0;
     end
     value=(!checkpoint && preview'''),
           ('translate(lookahead,preview_write)', "translate(lookahead,1'b1)"),
           ('(preview && change_mode)', '(preview && preview_write && change_mode)'),
           ('!checkpoint && preview && change_chr', '!checkpoint && preview && preview_write && change_chr'),
           ('state_reg==33 ? pages[state_lane]', 'state_reg==33 ? predicted_chr[17:10]'))
    # While paused the address inputs may remain static for an entire slot.
    # always_comb includes the pages, mode and checkpoint lane *inside* the
    # function in the sensitivity list, including after a same-address write.
    change(dest, 'cart_nrom.sv',
           ("wire [7:0] mapped=translate(ppu,1'b0);", """logic [7:0] mapped,predicted;
 always_comb begin
   mapped=translate(ppu,1'b0);
   predicted=translate(lookahead,1'b1);
 end"""),
           ("assign predicted_chr={translate(lookahead,1'b1),", 'assign predicted_chr={predicted,'))
    change(dest, 'nes_live_joint.sv', (".bat_valid(1'b0)", ".bat_valid(bat_pending && local_rvalid)"))
    change(dest, 'nes_checkpoint_spi.sv', ('     // A cold slot load', '''     BAT_RD,BAT_WR:if(permitted && !operation && !sleeping && index<8192)begin
      bat_addr<=index[12:0];bat_data<=battery_input;
      bat_read<=op==BAT_RD;bat_write<=op==BAT_WR;battery_available<=0;
     end
     // A cold slot load'''))


if __name__ == '__main__':
    prepare(OUT / sys.argv[1] / 'v26')
