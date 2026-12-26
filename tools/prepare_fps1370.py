# SPDX-License-Identifier: MIT
"""Additional MMC3 mixed-CHR service opportunities during visible nametable fetches."""
import shutil,sys
from prepare_boards1311 import PROBES,REPO,edit
from prepare_boards1348 import TREE,NAME
BASE=PROBES/'nes-window1369/arm01'
OUT=PROBES/'nes-window1370'
REF=PROBES/'nes-window1348/trial02'
def board(trial):
    b=trial/TREE
    shutil.copytree(REF/'fit/inputs',b)
    edit(b/'rtl/nes.v',
        ('// Qualified only for this fixed NTSC/MMC3 wrapper. No CPU/PPU CE is changed.\r\nassign native_fill_slot=div_cpu==3 && scanline_ppu>=242 && scanline_ppu<260 &&',
         '''// NTSC MXR. Dots 1 and 2 fetch nametable data, before pattern reads.
 // Keep CPU/DMA and live reader guards, including pending PPU speculation.
wire nt_room1370=scanline_ppu<240 && !ppu_cycle[8] &&
                 (ppu_cycle[2:0]==1 || ppu_cycle[2:0]==2);
assign native_fill_slot=({div_cpu[4:3],div_cpu[1:0]}==4'b0011) &&
 (nt_room1370 || (scanline_ppu>=242 && scanline_ppu<260)) &&'''),
        (' cpu_rnw && cpu_addr[15];',' cpu_rnw && (cpu_addr[15] || cpu_addr[15:13]==0);'))
    # cart_nrom.sv maps $0000–1fff to $380000 and $8000–ffff to PRG.
    # Raw CPU read gate above already excludes IO, work RAM and DMA.
    edit(b/'nes_rom_service.sv',('&&!prefetch_need&&cpu_valid&&cpu_address_valid;',
        "&&!prefetch_need&&((cpu_valid&&cpu_address_valid) || (cpumem_addr[21] && !cpumem_addr[18]));"))
    edit(b/'nes_native_arbiter165.sv',('NTSC/MMC3 vblank CPU-cache-hit slot','NTSC/MXR nametable or vblank slot with CPU hit or internal RAM'))
def arm(trial):
    for mode in ('debug','release'):
        link=trial/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        if mode=='release':continue
        s=link/'src'
        for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
            f=s/name
            data=f.read_bytes()
            for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                data=data.replace(key+b'1369',key+b'1370')
            assert data!=f.read_bytes()
            f.write_bytes(data)
        # Keep the 1008 full-rate gaps and all 12 peaks. The final three
        # counters also cover the tail of a faster run beyond 1008 ACKs.
        edit(s/'nes_native_runtime165.c',('12*8+5','12*8+7',2),
            ('   if(now-prev>peak[0]){','''   if(s->frames>1 && now-prev>=42000000u)ptrcache[1860]++;
   if(nes_trace166.last_display_tick-4700u<400u)ptrcache[1861]++;
   if(nes_trace166.last_display_tick-2000u<500u)ptrcache[1862]++;
   if(now-prev>peak[0]){'''))
        edit(s/'nes_menu_diagnostic.c',(r' printf("NES %uKiB SPI1/32\n",geometry);',''))
        # These two UART-only messages never wrote a file. Leave all SD paths intact.
        edit(s/'nes_menu_diagnostic.c',
            ('RAM/UART;','RAM;'),
            ('static void save_report(', 'static __attribute__((noinline,noclone)) void save_report('),
            (' printf("%s",text);',''),
            (' if(!safe_to_reload)save_report("BLOCKED_RESET_HELD",false);',''),
            ('save_report("RETURN_READY_RESET_RELEASED",false);',''))
        edit(s/'nes_checkpoint112.c',(' next_or_progress=1',''))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    (arm if sys.argv[1]=='arm' else board)(OUT/sys.argv[2])
