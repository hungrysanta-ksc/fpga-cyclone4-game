# SPDX-License-Identifier: MIT
from prepare_cart1464 import OUT as BASE,client,read,edit
from spi_fps1463 import boards
from pathlib import Path
from shutil import copytree,copyfile
import sys

OUT=BASE.parent/'nes-window1465'
STRICT='m5u cool m5d n19r lag 191 m5f chrram chrram-debug'.split()
def sources():
    b=boards()
    for k,f in {'191':'fit2','m5f':'m5f/fit','chrram':'chrram/fit','chrram-debug':'chrram-debug/fit2'}.items():
        b[k]=BASE/f/'inputs'
    return b

def prepare(k):
    b=sources()[k]
    dst=OUT/k/'board'
    copytree(b,dst)
    copyfile(client(k)/'sink-program.hex',dst/'sink-program.hex')
    assert read(dst)==read(client(k))
    p=dst/'nes_native_raster181.sv'
    if k in STRICT:
        # $2001 bits 1 and 2 clip only visible layers. Preserve all color,
        # non-backdrop, mid-row and scroll checks, including raw exceptions.
        edit(p,('line_mask==0',"(line_mask & 8'hf9)==0"),
             ('display_mask!=0',"(display_mask & 8'hf9)!=0"),
             ('{2{line_mask[1]}}','{2{line_mask[3] && line_mask[1]}}'))
    needle='nes_native_capture201 native_frame('
    code=Path(__file__).with_name('flash_cart1465.sv').read_text()
    edit(dst/'nes_live_joint.sv',(needle,code+'\n'+needle),
        ('snapshot_ready && !hold_core)', 'snapshot_ready && !hold_core && !defer1465)'))
COMPACT=('m5u','191')

def compact(k):
    assert k in COMPACT
    dst=OUT/k/'compact'
    copytree(OUT/k/'board',dst)
    copyfile(OUT/'m5f/board/nes_native_raster181.sv',dst/'nes_native_raster181.sv')

def arm():
    link=OUT/'trial/debug/link'
    copytree(BASE/'trial/debug/link',link)
    for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
        edit(link/'src'/n,('1464','1465',c))
    for p in (link/'src').glob('nes_*.c'):p.touch()
    copytree(BASE/'trial/release/link',OUT/'trial/release/link')
if __name__=='__main__':
    if 'arm' in sys.argv:arm()
    elif 'compact' in sys.argv:
        for k in COMPACT:compact(k)
    else:
        for k in sys.argv[1:] or STRICT:prepare(k)
