# SPDX-License-Identifier: MIT
"""MMC5 IRQ and split window corrections."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit

from test_boards1352 import PRIOR,OUT,BASE,TREE
from prepare_boards1351 import NAME


def board(dst,*,split_only=False):
    b=dst/TREE
    shutil.copytree(BASE,b)
    # MMC5 acknowledges a pending scanline IRQ on either NMI vector read.
    # A checkpoint can be taken after the compare but before this fetch.
    edit(b/'cart_nrom.sv',("prg_ain==16'h5204)pending<=0;", "(prg_ain==16'h5204 || prg_ain[15:1]==15'h7ffd))pending<=0;"))
    edit(b/'nes_native_raster181.sv',
         (' || (display_mask[4] && display_mask[2]!=display_mask[1])',''),
         ('display_mask[1]!=normal_mask[1]','display_mask[2:1]!=normal_mask[2:1]'),
         ('{2{line_mask[1]}}',"(line_mask[3] ? line_mask[2:1] : 2'b00)"),
         ('line_mask==0 &&',"(line_mask & 8'hf9)==0 &&"),
         ('display_mask!=0 &&',"(display_mask & 8'hf9)!=0 &&"))
    if split_only:return
    # The original 65816 rejects $1a at SEAL. Reuse the verified four-mode
    # window decoder and its complete L+R client.
    from prepare_boards1333 import program
    (b/'sink-program.hex').write_bytes((program().hex('\n')+'\n').encode())
    # The 33 cells already include the complete 14-bit tile and attribute.
    # Keep the independent per-line fine Y and any plane exceptions.
    edit(b/'nes_native_compact181.sv',
         ("different || !previous_valid || row_fine==0 || row_fine!=last_fine+3'd1","different || !previous_valid"),
         ("row_fine,last_fine;", "row_fine;"),
         ("last_fine<=0;", "",2),("last_fine<=row_fine;", ""))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree((PRIOR/'arm02')/mode/'link',link)
        s=link/'src'
        edit(s/'nes_planner211.c',
             ('(nes_board_id>=0xaa && nes_board_id<=0xac) || (unsigned)(nes_board_id-0x97)<=1',
              '(nes_board_id>=0xaa && nes_board_id<=0xac) || (unsigned)(nes_board_id-0xb8)<=1 || (unsigned)(nes_board_id-0x97)<=1'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1351')
                    data=data.replace(prefix+b'1351',prefix+b'1352')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    trial=OUT/sys.argv[1]
    if sys.argv[2]=='arm':arm(trial)
    elif sys.argv[2]=='board':board(trial)
    elif sys.argv[2]=='split':board(trial,split_only=True)
    else:raise ValueError(sys.argv[2])
