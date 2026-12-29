# SPDX-License-Identifier: MIT
"""Check that the exact suited A4 geometry made it into the routed image."""
from pathlib import Path
import sys
import json
import hashlib
from prepare_lag1445 import OUT
from package_nes_kirby1027 import timing
from image_cart1413 import check_sram

def verify(choice):
    name={3:'lag',4:'env',5:'fm',6:'flash',7:'split'}[choice]
    fit=OUT/('fit'+str(choice))
    def sources(root):
        return {f.relative_to(root):hashlib.sha256(f.read_bytes()).hexdigest()
                for f in root.rglob('*') if f.is_file()}
    board=sources(OUT/name)
    assert board and board==sources(fit/'inputs')
    if choice==7:
        parent=sources(OUT/'flash')
        assert board.keys()==parent.keys() and {p.as_posix() for p in board if parent[p]!=board[p]}=={'nes_source_epoch207.sv'}
    if choice in (6,7):
        parent=sources(OUT/'fm')
        unretimed=sources(OUT/'flash')
        assert unretimed.keys()==parent.keys() and {p.as_posix() for p in unretimed if parent[p]!=unretimed[p]}=={'nes_native_frame201.sv'}
    assert 'address_hold[19]' in (fit/'board.map.rpt').read_text(errors='ignore')
    assert any('|address_hold[19]' in l and 'Stuck at GND' in l
               for l in (fit/'board.map.rpt').read_text(errors='ignore').splitlines())
    fit_info=timing(fit)
    check_sram('lag',fit,fit_info)
    fit_info['inputs_checked']=len(board)
    fit_info['sha256']=hashlib.sha256((fit/'board.rbf').read_bytes()).hexdigest()
    fit_info['audio']='fm' if choice>=5 else name
    fit_info['variant']=name
    print(json.dumps(fit_info,indent=2))
    (fit/'lag-result.json').write_text(json.dumps(fit_info,indent=2)+'\n')
    return fit_info

if __name__=='__main__':
    verify(int(sys.argv[1]))
