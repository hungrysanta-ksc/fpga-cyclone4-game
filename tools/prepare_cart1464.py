# SPDX-License-Identifier: MIT
"""Make the 191 wait decision on the same committed mapper view as consumption."""
from image_fps1462 import fit_for, client, read
from spi_fps1463 import OUT as BASE
from shutil import copytree
from prepare_boards1311 import edit

OUT=BASE.parent/'nes-window1464'
OLD=fit_for('191')/'inputs'
NEW=OUT/'committed'

def board():
    copytree(OLD,NEW,dirs_exist_ok=True)
    assert read(OLD)==read(client('191'))
    # A hint for an uncommitted write can occupy the physical reader
    # when the old bank is still needed. Use committed banks on both ports.
    edit(NEW/'rtl/nes.v',('.game158_preview_write(mw_int && !reset_noSS)',".game158_preview_write(1'b0)"),('''// Only non-consuming sprite address/read edges see the preview. Mapper state,
// A12 IRQ inputs and all consuming read phases keep their original timing.
assign ppumem_addr  = sprite_preview699 ? mapper_preview703 : chr_linaddr;'''.replace('\n','\r\n'),'''// The raw CPU write may be visible before cart_ce. A preview hit on the
// new bank cannot satisfy the current sprite byte in the committed bank.
// Keep prediction on the idle-only hint port, never on the sampled bus.
assign ppumem_addr  = chr_linaddr;'''.replace('\n','\r\n')))


from pathlib import Path
from shutil import copyfile
TARGETS=('m5f','chrram','chrram-debug')

def flash(k):
    dst=OUT/k/'board'
    copytree(fit_for(k)/'inputs',dst,dirs_exist_ok=True)
    copyfile(client(k)/'sink-program.hex',dst/'sink-program.hex')
    assert read(dst)==read(client(k))
    needle='nes_native_capture201 native_frame('
    code=Path(__file__).with_name('flash_cart1464.sv').read_text()
    edit(dst/'nes_live_joint.sv',(needle,code+'\n'+needle),
         ('.display_mask(native_display_mask),','.display_mask(mask1464),'))

def compact(k):
    assert k in TARGETS[1:]
    dst=OUT/k/'compact'
    copytree(OUT/k/'board',dst)
    name='nes_native_raster181.sv'
    copyfile(fit_for('m5f')/'inputs'/name,dst/name)

def arm():
    for trial in ['trial','long']:
        link=OUT/trial/'debug/link'
        copytree(BASE/trial/'debug/link',link)
        for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(link/'src'/n,('1463','1464',c))
        for p in (link/'src').glob('nes_*.c'):p.touch()
    copytree(BASE/'trial/release/link',OUT/'trial/release/link')

if __name__=='__main__':
    import sys
    if 'arm' in sys.argv:arm()
    elif 'compact' in sys.argv:
        for k in sys.argv[2:]:compact(k)
    elif 'flash' in sys.argv:
        for k in TARGETS:flash(k)
    else:board()
