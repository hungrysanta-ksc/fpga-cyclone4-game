# SPDX-License-Identifier: MIT
"""Require matching routed inputs, PSRAM/SRAM pin timing and independent DAC checks."""
from prepare_lag1446 import OUT, BASE
from package_nes_kirby1027 import timing
from image_cart1413 import check_sram
from hashlib import sha256
import json

FIT=OUT/'fit'

def verify():
    def inventory(root):
        return {f.relative_to(root).as_posix():sha256(f.read_bytes()).hexdigest()
                for f in root.rglob('*') if f.is_file()}
    board=inventory(OUT/'lag')
    before=inventory(BASE)
    assert board and board==inventory(FIT/'inputs') and before.keys()==board.keys()
    changed=sorted(k for k in board if board[k]!=before[k])
    assert changed==['cart_nrom.sv','nes_dac162.sv','rtl/nes.v']
    assert any('|address_hold[19]' in l and 'Stuck at GND' in l
               for l in (FIT/'board.map.rpt').read_text(errors='ignore').splitlines())
    result=timing(FIT)
    check_sram('lag',FIT,result)
    result.update(inputs_checked=len(board),modified=changed)
    for name,marker in [('mapper','PASS VRC7a PRG banks'),('synth','MAPRAM restore 256 samples'),
                        ('level','PASS FM 1445/1446 DAC, menu pause/resume and APU')]:
        log=(OUT/f'{name}-vsim.log').read_text(errors='replace')
        assert marker in log and '# Errors: 0,' in log
    spans=json.loads((OUT/'gain.json').read_bytes())
    assert spans['volume8']['1446']>=12*spans['volume8']['1445']>0
    assert spans['paused']['1446']<=4 and spans['paused']['1445']>=50
    result.update(synthetic_dac_spans=spans)
    return result

if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
