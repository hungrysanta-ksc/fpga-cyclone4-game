# SPDX-License-Identifier: MIT
"""Qualify V47 for the same CPU-hit or local-RAM CIRAM slots as CS1."""
from play_fps1470 import OUT
from prepare_boards1311 import edit
from shutil import copytree
from package_boards1311 import decode
from zipfile import ZipFile


def board():
    old = OUT.parent/'nes-window1468/v47'
    with ZipFile(OUT.parent/'nes-window1469/handoff/NES-1469-RELEASE-SD-ROOT.zip') as z:
        assert decode(z.read('sd2snes/nes-v47.bi3')) == (old/'fit/board.rbf').read_bytes()
    dst = OUT/'active/v47'
    copytree(old/'fit/inputs',dst)
    cart = (dst/'cart_nrom.sv').read_text()
    assert "25'h380000 | prg_ain[10:0]" in cart and 'assign vram_ce=chr_ain_orig[13]' in cart
    assert "11'h740,vram_a10,chr_ain_orig[9:0]" in cart
    arb = dst/'nes_native_arbiter165.sv'
    assert 'slot && core_safe && !core_request && mem_ready' in arb.read_text()
    assert 'if(!mem_response && age>=6)fault<=1;' in arb.read_text()
    v = dst/'rtl/nes.v'
    assert '!dma_aout_enable && !apu_dma_request' in v.read_text()
    edit(v, ('// Qualified only for this fixed NTSC/MMC3 wrapper. No CPU/PPU CE is changed.',
             '// V47 uses local CIRAM. Keep ROM demand, prefetch, CPU and DMA exclusions.'),
         ('assign native_fill_slot=div_cpu==3 && scanline_ppu>=242 && scanline_ppu<260 &&',
          """wire nt_room1470 = scanline_ppu<240 && !ppu_cycle[8] &&
                   (ppu_cycle[2:0]==1 || ppu_cycle[2:0]==2);
assign native_fill_slot=(div_cpu==3 || div_cpu==7) &&
 (nt_room1470 || (scanline_ppu>=242 && scanline_ppu<260)) &&"""),
         (' cpu_rnw && cpu_addr[15];',' cpu_rnw && (cpu_addr[15] || cpu_addr[15:13]==0);'))
    edit(dst/'nes_rom_service.sv',
         ('&&!prefetch_need&&cpu_valid&&cpu_address_valid;',
          "&&!prefetch_need&&((cpu_valid&&cpu_address_valid) || cpumem_addr[21:18]==4'he);"))
    edit(arb, ('NTSC/MMC3 vblank CPU-cache-hit slot','NTSC CIRAM or vblank slot with CPU hit or local RAM'))


def carry(src, dst):
    """Keep the upper counter off the low-byte carry path at 168 MHz."""
    copytree(src,dst)
    loader=dst/'nes_rom_loader.sv'
    text=loader.read_text()
    assert '18\'d0' in text and 'count_increment_data' in text
    marker=' wire count_increment_data=!active_reset && phase[RELEASE] && !stop;'
    edit(loader,(marker,marker+"""
 // The low byte of both the initial count and total is zero. Advance
 // the lookahead only with the same count enable as loaded_bytes.
 reg full1470;
 always @(posedge mem_clk or posedge reset)
  if(reset)full1470<=0;
  else if(count_update)full1470<=count_increment_data && loaded_bytes[7:0]==8'hfe;"""))
    for i in range(8,20):
        before=f'loaded_bytes[{i}] ^ (&loaded_bytes[{i-1}:0])'
        c='full1470' if i==8 else f'(full1470 && (&loaded_bytes[{i-1}:8]))'
        edit(loader,(before,f'loaded_bytes[{i}] ^ '+c))


if __name__ == '__main__':
    if not (OUT/'active/v47').exists():
        board()
    carry(OUT/'active/v47',OUT/'carry/v47')
