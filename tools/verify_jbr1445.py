# SPDX-License-Identifier: MIT
"""Verify 1445 JBR fit and exact simulation input equivalence."""
from prepare_jbr1445 import OUT
from package_nes_kirby1027 import timing
import hashlib
import json

def verify():
    fit=OUT/'town-fit'
    result=timing(fit)
    data=(fit/'board.map.rpt').read_text(errors='replace')
    for pin in ('RAM_WE','RAM_OE'):
        assert f'Pin "{pin}" is stuck at VCC' in data
    def inventory(root):
        return {str(f.relative_to(root)):f.read_bytes() for f in root.rglob('*') if f.is_file()}
    old=inventory(fit/'inputs')
    new=inventory(OUT/'jbr')
    assert old==new
    # The initial reference is optional on fresh rebuilds. Always check
    # the routed input against the source used for the new simulations.
    if (OUT/'fit/inputs').is_dir():
        before=inventory(OUT/'fit/inputs')
        assert old.keys()==before.keys()
        assert {n for n in old if old[n]!=before[n]}=={'cart_nrom.sv','nes_native_frame201.sv'}
        # The only change in the simulated core is declaration order.
        nets=b'reg half;\nreg [1:0] enables;\nwire [63:0] pulses;\n'
        p=before['cart_nrom.sv']
        for line in nets.splitlines(True):
            assert p.count(line)==1
            p=p.replace(line,b'')
        assert p.replace(b'assign SaveStateBus_Dout =',nets+b'assign SaveStateBus_Dout =')==new['cart_nrom.sv']
    result.update(simulation_source_count=len(new),external_sram='OE and WE tied high',
                  rbf_sha256=hashlib.sha256((fit/'board.rbf').read_bytes()).hexdigest())
    return result

if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
