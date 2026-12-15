# SPDX-License-Identifier: MIT
"""Re-run the two STOPs on a candidate ELF with the selected SMB3 profile."""
from menu_nes_live1264 import Base,lab,exercise,Path,sys
from save_nes_menu1265 import apply

def run(root,mode,selection,offset):
    lab.STACK=0x2000fd00
    a=Base(offset,root/mode/"candidate/image.elf")
    apply(a,selection)
    dest=root/mode/f"pin{offset}"
    exercise(a,dest)
    assert a.stopped and a.i==199 and a.cart==lab.MENU and a.cs is None

if __name__=="__main__":run(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]),int(sys.argv[4]))
