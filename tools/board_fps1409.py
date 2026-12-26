# SPDX-License-Identifier: MIT
"""Keep debug uploads and PSRAM-preloaded release BEGIN on the same FPGA."""
import shutil,sys
from play_fps1408 import OUT as BASE, REPO, edit
from package_fps1408 import TREES
OUT=BASE.parent/'nes-window1409'
TARGETS=('m5a','m5j','b153','fk')

def board(name,trial):
    assert name in TARGETS
    dst=OUT/trial/name
    shutil.copytree(BASE/TREES[name]/name,dst)
    spi=dst/'nes_rom_spi.sv'
    if name in ('m5j','m5a'):
        # bit 0 chooses the transport. Match every other bit including bit 6.
        arg='42' if name=='m5j' else '02'
        edit(spi,(f"bound || arg!=8'h{arg}",f"bound || (arg & 8'hfe)!=8'h{arg}"))
    elif name=='b153':
        edit(spi,("arg!=2:(command==8'h64)","(arg!=2 && arg!=3):(command==8'h64)"),
             ("|| command_finish;","|| command_finish || (pending && pending_command==2 && load_chr32);"))
        edit(dst/'nes_rom_loader.sv',('chr32<=load_chr32;', "chr32<=1'b0;"),
             ('if(!count_increment_data)loaded_bytes<=0;', 'if(!count_increment_data)loaded_bytes<=(count_begin && load_chr32 && !active_reset) ? total : 0;'),
             ('if(!count_increment_data)count_complete<=0;', 'if(!count_increment_data)count_complete<=count_begin && load_chr32 && !active_reset;'))
    else:
        # The joint's ready signal already covers the first 8 KiB of RAM
        # while the core is running. Reuse that decode at the wait boundary.
        joint=(dst/'nes_live_joint.sv').read_text()
        assert "rom_ppu_valid=ppu_from_rom || (memory_ready && (ppumem_addr[21:13]==9'h100))" in joint
        assert 'common_reset=raw_stop || !memory_ready;' in joint
        assert trial in ('fk01','fk02')
        if trial=='fk01':
            edit(dst/'rtl/nes.v',("sprite_preview699 && !cycle[0];", "ppumem_addr[17:13]!=0;"))
        else:
            edit(dst/'rtl/nes.v',("ppumem_addr[21:18]==4'h8 &&\r\n   sprite_preview699 && !cycle[0];","ppumem_addr[21:18]==4'h8;"))

if __name__=='__main__':board(*sys.argv[1:])
