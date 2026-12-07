"""Open idle MMC5 pattern ROM slots during background nametable reads."""
from prepare_cart1156 import OUT as PRIOR,CARTS,GAMES,rom,ROOT,copytree,edit
OUT=PRIOR.with_name('nes-cart1157')
BOARD=OUT/'m5z'
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def wide():
    copytree(PRIOR/'m5z',BOARD,dirs_exist_ok=True)
    edit(BOARD/'rtl/nes.v',
         ('// Qualified only for this fixed NTSC/MMC3 wrapper. No CPU/PPU CE is changed.\nassign native_fill_slot=div_cpu==3 && scanline_ppu>=242 && scanline_ppu<260 &&',
          '''// NTSC m5z: dots 1/2 of a visible BG group fetch nametable data.
 // Even from div_ppu=3 on dot 2, the low plane is 17 edges away.
 // CPU is reading internal RAM or has a validated hit. No writes/IO/DMA.
wire bg_room=scanline_ppu<240 && !ppu_cycle[8] &&
             (ppu_cycle[2:0]==1 || ppu_cycle[2:0]==2);
assign native_fill_slot=(div_cpu==3 || div_cpu==7) &&
 (bg_room || (scanline_ppu>=242 && scanline_ppu<260)) &&'''),
         (' cpu_rnw && cpu_addr[15];', ' cpu_rnw && (cpu_addr[15] || cpu_addr[15:13]==0);'))
    edit(BOARD/'nes_rom_service.sv',('&&!prefetch_need&&cpu_valid&&cpu_address_valid;',
         "&&!prefetch_need&&((cpu_valid&&cpu_address_valid) || cpumem_addr[24:11]==14'h700);"))
    edit(BOARD/'nes_native_arbiter165.sv',
         ('// NTSC/MMC3 vblank CPU-cache-hit slot; this is NOT an arbitrary idle arbiter.',
          '// NTSC m5z nametable or vblank slot, internal RAM or validated CPU hit.'))

def board():
    wide()
    # m5z maps only PRG (000000..07ffff), CPU RAM (380000..3807ff),
    # work RAM (3c0000..3c1fff) and open bus (3fffff). Match the region
    # without routing the entire CPU address bus to the shared reader.
    b=OUT/'m5z-slim'
    copytree(BOARD,b,dirs_exist_ok=True)
    edit(b/'nes_rom_service.sv',("cpumem_addr[24:11]==14'h700",
         "(cpumem_addr[21] && !cpumem_addr[18])"))
    edit(b/'rtl/nes.v',('(div_cpu==3 || div_cpu==7)', "({div_cpu[4:3],div_cpu[1:0]}==4'b0011)"))

    copytree(b,BOARD,dirs_exist_ok=True)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    for f in (link/'src').glob('nes_*.c'):
        f.write_bytes(f.read_bytes().replace(b'debug1156',b'debug1157').replace(b'DEBUG1156',b'DEBUG1157').replace(b'edition=1156',b'edition=1157'))
        f.touch()

    if mode=='debug':
        edit(link/'src/nes_runtime_board165.inc',('buf[1]=1156;', 'buf[1]=1157;'))
if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
