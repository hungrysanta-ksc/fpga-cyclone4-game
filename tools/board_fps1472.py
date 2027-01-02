# SPDX-License-Identifier: MIT
"""Only admit visible slots when the nametable is actually in local RAM."""
from rtl_fps1472 import BASE,OUT
from prepare_boards1311 import edit
from shutil import copytree
import sys

def expand(k,src,guard=False):
    dst=OUT/'active'/k
    cart=(src/'cart_nrom.sv').read_text()
    assert ("11'h740,vram_a10,chr_ain_orig[9:0]" in cart and
            ("25'h380000 | prg_ain[10:0]" in cart or "{14'h700,prg_ain[10:0]}" in cart))
    assert ('nt_internal=ppu[13] && !mode[4]' in cart if guard else 'assign vram_ce=chr_ain_orig[13]' in cart)
    a=(src/'nes_native_arbiter165.sv').read_text()
    assert 'slot && core_safe && !core_request && mem_ready' in a and 'if(!mem_response && age>=6)fault<=1;' in a
    copytree(src,dst)
    vis="vram_ce && " if guard else ""
    edit(dst/'rtl/nes.v',
         ('// Qualified only for this fixed NTSC/MMC3 wrapper. No CPU/PPU CE is changed.',
          '// Local CIRAM dot or vblank, with all demand and DMA exclusions retained.'),
         ('assign native_fill_slot=div_cpu==3 && scanline_ppu>=242 && scanline_ppu<260 &&',
          f"""wire nt_room1472 = {vis}scanline_ppu<240 && !ppu_cycle[8] &&
                   (ppu_cycle[2:0]==1 || ppu_cycle[2:0]==2);
assign native_fill_slot=(div_cpu==3 || div_cpu==7) &&
 (nt_room1472 || (scanline_ppu>=242 && scanline_ppu<260)) &&"""),
         (' cpu_rnw && cpu_addr[15];',' cpu_rnw && (cpu_addr[15] || cpu_addr[15:13]==0);'))
    edit(dst/'nes_rom_service.sv',('&&!prefetch_need&&cpu_valid&&cpu_address_valid;',
        "&&!prefetch_need&&((cpu_valid&&cpu_address_valid) || cpumem_addr[21:18]==4'he);"))


def compact(k):
    src=OUT/'active'/k
    dst=OUT/'compact'/k
    copytree(src,dst)
    f=dst/'nes_rom_spi.sv'
    assert "if(pending && pending_command==4'h7)check_request_tag<=check_next;" in f.read_text()
    edit(f,('assign check_address=check_next;', 'assign check_address=check_request_tag;'))
    # Match only the CPU ROM hit subset of the slots when tight on LABs.
    edit(dst/'nes_rom_service.sv',("((cpu_valid&&cpu_address_valid) || cpumem_addr[21:18]==4'he)",'cpu_valid&&cpu_address_valid'))
    edit(dst/'rtl/nes.v',('cpu_rnw && (cpu_addr[15] || cpu_addr[15:13]==0);','cpu_rnw && cpu_addr[15];'))
EXTRA="mdu jh v26 v2u gim bnd t48u ex5 m12 m36 n163".split()
def common(k):
    from pad_fps1472 import source
    src=source(k)
    assert k in EXTRA
    cart=(src/'cart_nrom.sv').read_text()
    dst=OUT/'active'/k
    copytree(src,dst)
    a=(dst/'nes_native_arbiter165.sv').read_text()
    assert 'slot && core_safe && !core_request && mem_ready' in a and 'if(!mem_response && age>=6)fault<=1;' in a
    v=dst/'rtl/nes.v'
    assert '!dma_aout_enable && !apu_dma_request' in v.read_text()
    assert '&&!prefetch_need&&cpu_valid&&cpu_address_valid;' in (src/'nes_rom_service.sv').read_text()
    assert "11'h740,vram_a10,chr_ain_orig[9:0]" in cart or "22'h3a0000|{11'd0,va,chr_ain_orig[9:0]}" in cart
    cond='' if 'assign vram_ce=chr_ain_orig[13]' in cart else 'vram_ce && '
    edit(v,('assign native_fill_slot=div_cpu==3 && scanline_ppu>=242 && scanline_ppu<260 &&',
          f"""wire nt_room1472 = {cond}scanline_ppu<240 && !ppu_cycle[8] &&
                   (ppu_cycle[2:0]==1 || ppu_cycle[2:0]==2);
assign native_fill_slot=(div_cpu==3 || div_cpu==7) &&
 (nt_room1472 || (scanline_ppu>=242 && scanline_ppu<260)) &&"""))
    v.write_bytes(v.read_bytes().replace(b'Qualified only for this fixed NTSC/MMC3 wrapper.',b'Local CIRAM opportunities with CPU hits only.'))

def narrow(k):
    tree=OUT/'compact'/k
    copytree(OUT/'active'/k,tree)
    # Keep only the original CPU phase to reduce the fanout of the grant.
    edit(tree/'rtl/nes.v',('(div_cpu==3 || div_cpu==7) &&','div_cpu==3 &&'))
    if k=='gim':
        spi=tree/'nes_rom_spi.sv'
        assert "if(pending && pending_command==4'h7)check_request_tag<=check_next;" in spi.read_text()
        edit(spi,('assign check_address=check_next;', 'assign check_address=check_request_tag;'))

def carry(src, dst):
    """Keep the upper counter off the low-byte carry path at 168 MHz."""
    copytree(src,dst)
    loader=dst/'nes_rom_loader.sv'
    text=loader.read_text()
    assert ("17'd0};" in text or "total=20'h60000;" in text) and 'count_increment_data' in text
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


if __name__=='__main__':
    for k in sys.argv[1:]:
        if k in ('vrc6','f7u'):
            expand(k,BASE/('hit/vrc6' if k=='vrc6' else 'active/'+k),k=='vrc6')
            if k=='f7u':compact(k)
        else:
            common(k)
            if k in ('bnd','gim'):
                narrow(k)
                carry(OUT/'compact'/k,OUT/'carry'/k)
