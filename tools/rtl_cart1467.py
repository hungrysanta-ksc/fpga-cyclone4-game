# SPDX-License-Identifier: MIT
"""Replay an identical split test on the compatible 1467 collector inputs."""
from prepare_cart1467 import OUT,BASE,audit
from loader_cart1102 import run,TESTS
from plan_cart1106 import fields
import rtl_cart1465 as flash
from unittest.mock import patch
import traceback

def compare(k):
    data=fields(k,OUT=OUT,edition=1338)
    expected=fields("p675",OUT=BASE/"fixed/old",edition=1338)
    # Different compactors can coalesce duplicate 33-word rows.
    def full(p):
        assert len(p[1])==224
        return [(x&7,p[0][33*(x>>3):33*(x>>3)+33]) for x in p[1]]
    assert full(data)==full(expected) and data[2:]==expected[2:],k

def check(k):
    b=OUT/k/'board'
    tx=(b/'nes_native_frame201.sv').read_text()
    ports=".snapshot_conflict(1'b0)," if 'snapshot_conflict' in tx else ''
    if 'input wire address_change' in tx:ports+=".address_change(1'b0),.pattern_data(8'hff),"
    if 'blank_bg' in tx:ports+=".blank_bg('0),"
    tb=(TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace(' dut(',' dut('+ports)
    files='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'
    if 'nes_blank_bg1440' in tx:
        module,=[p.stem for p in b.glob('nes_*.sv') if 'module nes_blank_bg1440' in p.read_text(errors='ignore')]
        files+=' '+module
    key='p675'
    pin=BASE/'fixed/old'/f'{key}-pins.txt'
    log=run('replay-1338-'+k,b,'replay1106',tb,files,OUT=OUT,pins=pin)
    assert 'valid=1 errors=0000000 patcherr=00 rows=224' in log
    compare(k)
    print('PASS pins',k,flush=True)
    if k!='sxu':
        with patch.object(flash,'OUT',OUT):
            flash.test(k)
            if k in ('m5f','chrram','chrram-debug'):flash.gray(k)
if __name__=='__main__':
    failed=[]
    for k,v in audit().items():
        if v['status']!='candidate':continue
        import sys
        if sys.argv[1:] and k not in sys.argv[1:]:continue
        try:check(k)
        except Exception:
            failed.append(k)
            traceback.print_exc()
    assert not failed,failed
