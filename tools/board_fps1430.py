# SPDX-License-Identifier: MIT
"""Transfer the CS1 NTSC release and tile read policy to the MN4 guest."""
import shutil
from prepare_fps1430 import OUT, PROBES, edit
from prepare_fps1404 import program

TREE='mn4'
IMAGE='nes-mn4.bi3'
OLD=PROBES/'nes-window1425/alien/tail02'
RTL=OUT/'mn4-active'
IDS=(0x97,0x98,0x9e,0xa7)


def board():
    dst=RTL/TREE
    shutil.copytree(OLD/'fit/inputs',dst)
    cart=(dst/'cart_nrom.sv').read_text()
    assert "prg_ain<16'h2000 ? (25'h380000|{14'd0,prg_ain[10:0]})" in cart
    arb=(dst/'nes_native_arbiter165.sv').read_text()
    assert 'slot && core_safe && !core_request && mem_ready' in arb
    assert 'if(!mem_response && age>=6)fault<=1;' in arb
    v=dst/'rtl/nes.v'
    assert '!dma_aout_enable && !apu_dma_request' in v.read_text()
    edit(v,('assign native_fill_slot=div_cpu==3 && scanline_ppu>=242 && scanline_ppu<260 &&',
            '''// CIRAM reads leave the shared ROM available. DMA still takes priority.
wire nt_room1430 = scanline_ppu<240 && !ppu_cycle[8] &&
                   (ppu_cycle[2:0]==1 || ppu_cycle[2:0]==2);
assign native_fill_slot=(div_cpu==3 || div_cpu==7) &&
 (nt_room1430 || (scanline_ppu>=242 && scanline_ppu<260)) &&'''),
         (' cpu_rnw && cpu_addr[15];',' cpu_rnw && (cpu_addr[15] || cpu_addr[15:13]==0);'))
    edit(dst/'nes_rom_service.sv',
         ('&&!prefetch_need&&cpu_valid&&cpu_address_valid;',
          "&&!prefetch_need&&((cpu_valid&&cpu_address_valid) || cpumem_addr[21:18]==4'he);"))
    path=dst/'sink-program.hex'
    before=bytes.fromhex(path.read_text())
    assert before[0xdc:0xe3]==bytes.fromhex('e2 20 a9 e1 8f 00 70')
    path.write_bytes((program(before,ticks=2800,offset=0x1a70).hex('\n')+'\n').encode())


if __name__=='__main__':
    board()
