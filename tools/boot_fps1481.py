# SPDX-License-Identifier: MIT
"""Keep SPI73 on its seven-byte contract in diagnostic MMC3 images."""
from shutil import copytree,copyfile
from board_fps1480 import OUT as BASE,edit

OUT=BASE.parent/'nes-window1481'
TRIAL='fixed'
KEYS=('mn4','m36')

def prepare():
    for k in KEYS:
        dst=OUT/'debug'/k
        copytree(BASE/'debug'/k,dst)
        # 8-bit status: drive, active, six unused bits. 1480 accidentally
        # padded the three removed pins a second time, shifting off E6.
        edit(dst/'nes_screen_status151.sv',
             ("active_sync[1],3'd0,6'd0,16'd0,8'd3", "active_sync[1],6'd0,16'd0,8'd3"))
    root=OUT/TRIAL
    copytree(BASE/'edge/debug/link',root/'debug/link')
    copyfile(BASE/'edge/selectors.json',root/'selectors.json')
    stamp(root/'debug/link/src')

def stamp(src):
    edit(src/'nes_runtime_board165.inc',('buf[1]=1480;','buf[1]=1481;'))
    for n,c in [('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
        edit(src/n,('1480','1481',c))
    # Force rebuild of the includer of the RUN binary log header.
    (src/'nes_h1_stm32.c').touch()

if __name__=='__main__':prepare()
