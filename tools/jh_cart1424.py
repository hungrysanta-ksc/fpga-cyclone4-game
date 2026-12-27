# SPDX-License-Identifier: MIT
"""Combine the 128+128 KiB SS88006 and H3001 cartridges in a single image."""
import shutil
import sys
from pathlib import Path
from prepare_boards1311 import PROBES, bind_geometry, edit
from prepare_boards1355 import SMALL, single_load_epoch

OUT = PROBES / 'nes-window1424'


def prepare(trial):
    b = OUT / trial / 'jh'
    shutil.copytree(SMALL, b)
    edit(b/'board.qsf', ('NUM_PARALLEL_PROCESSORS 4', 'NUM_PARALLEL_PROCESSORS 2'))
    # Same ROM geometry and checkpoint memory as mapper 22. Only bind the
    # cartridge selector. No size muxes on the loader or the memory paths.
    edit(b/'nes_rom_spi.sv', ("snapshot<={8'ha1,", "snapshot<={8'hc2,", 2))
    bind_geometry(b, 'jh', 'e9', 'c2', 'c3', selector_only=True)
    single_load_epoch(b, vrc_comment=False)
    edit(b/'nes_source_epoch207.sv',
         ('exactly256KiB PRG+128KiB CHR-ROM, including its32KiB\n // mirror mode.',
          'exactly 128 KiB PRG and 128 KiB CHR-ROM.'))
    edit(b/'nes_probe.sv',
         ('input wire cart_ppu_ready,', 'input wire jh_small,cart_ppu_ready,'),
         ("64'd4)", "{49'd0,jh_small,14'd4})"))
    # Keep the existing CPU and PPU response waits. Notify raster tracking
    # only for writes that can change CHR or CIRAM translation.
    edit(b/'rtl/nes.v',
         ("(prg_addr[15:13]==3'b100 || prg_addr[15:13]==3'b101);",
          """(mapper_flags[14] ?
   (prg_addr[15:3]==13'h1600 || prg_addr==16'h9001) :
   (prg_addr[15:13]==5 || prg_addr[15:13]==6 ||
    {prg_addr[15:12],prg_addr[1:0]}==6'h3e));"""))
    cart = b/'cart_nrom.sv'
    top = cart.read_text().split('// SPDX-License-Identifier: MIT')[0]
    assert 'reg latch;' in top and 'assign chr_dout=' in top
    top = top[:top.index('reg latch;')] + """assign prg_bus_write=0;
assign prg_dout=prg_from_ram;
assign SaveStateBus_Dout[7:0]=cart_byte;
""" + top[top.index('assign chr_dout='):]
    top = (top.replace('VRC integration', 'JH integration').replace('vrc_byte', 'cart_byte')
           .replace('nes_cart1056 #(.MAPPER(22)) cartridge(',
                    'jh1424 cartridge(.irem(flags[14]),.checkpoint(Savestate_MAPRAMactive),'))
    assert 'jh1424 cartridge(' in top
    cart.write_bytes(top.encode() + Path(__file__).with_suffix('.sv').read_bytes())
    return b


if __name__ == '__main__':
    print(prepare(sys.argv[1]))
