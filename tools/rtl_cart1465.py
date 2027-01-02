# SPDX-License-Identifier: MIT
from prepare_cart1465 import OUT,sources,STRICT
from loader_cart1102 import run
from pathlib import Path
import sys
def test(k):
    old=k.startswith('old-')
    b=sources()[k[4:]] if old else OUT/k/('compact' if (OUT/k/'compact').exists() else 'board')
    tb=Path('tools/flash_test1465.sv').read_text()
    code=Path('tools/flash_cart1465.sv').read_text()
    if not old:
        joint=(b/'nes_live_joint.sv').read_text()
        assert code in joint and '&& !defer1465)' in joint
    tb=tb.replace('@FILTER@','wire defer1465=0;' if old else code).replace('@OLD@',str(int(old)))
    tb=tb.replace('@BLANK@',".blank_bg('0)," if 'blank_bg' in (b/'nes_native_frame201.sv').read_text() else '')
    files='nes_native_frame201 nes_native_planes165 nes_native_raster181 nes_native_compact181 nes_patch_capture181 nes_patch_rows181'
    if 'nes_blank_bg1440' in (b/'nes_native_frame201.sv').read_text():
        module,=[p.stem for p in b.glob('nes_*.sv') if 'module nes_blank_bg1440' in p.read_text(errors='ignore')]
        files+=' '+module
    print('Testing',k,flush=True)
    log=run(k,b,'test1465',tb,files,OUT=OUT)
    assert log.count('# PASS blank')==(3 if old else 5)
    print(k,'PASS',flush=True)
def cadence():
    code=Path('tools/flash_cart1465.sv').read_text()
    tb=Path('tools/cadence_cart1465.sv').read_text().replace('@FILTER@',code)
    log=run('cadence',OUT,'cadence1465',tb,'',OUT=OUT)
    assert log.count('# PASS cadence')==10
    print('PASS cadence',flush=True)

def gray(k):
    code=Path('tools/flash_cart1464.sv').read_text()
    b=OUT/k/'board'
    assert code in (b/'nes_live_joint.sv').read_text()
    tb=Path('tools/flash_test1464.sv').read_text().replace('@FILTER@',code)
    tb=tb.replace('@OLD@','0').replace('@PALETTE@','0f271929'*8)
    log=run('gray-'+k,b,'flash_test',tb,'nes_native_raster181',OUT=OUT)
    assert log.count('# PASS stride=')==10
    print('PASS grayscale',k,flush=True)

if __name__=='__main__':
    cadence()
    for k in sys.argv[1:] or ['old-m5u','old-cool',*STRICT]:
        test(k)
        if k in ('m5f','chrram','chrram-debug'):gray(k)
