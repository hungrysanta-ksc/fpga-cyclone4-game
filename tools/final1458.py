# SPDX-License-Identifier: MIT
"""Confirm the alignment fix in the final links did not change menu and save results."""
from pathlib import Path
from unittest.mock import patch
import sys
import json

import check_cart1458 as checks
import saves1458_slots as slots
import saves1458_test as banks
import saves1458_names as names
from boards1458 import OUT, MODES, ARM
from align1458 import ALIGNED
from package_boards1311 import sha


def main():
    dest=ALIGNED/'validation'
    (dest/'saves').mkdir(parents=True,exist_ok=True)
    with patch.multiple(checks,ARM=ALIGNED,OUT=dest),patch.object(slots,'NEW',ALIGNED),\
            patch.object(banks,'NEW',ALIGNED),patch.object(names,'NEW',ALIGNED):
        checks.targets()
        checks.battery()
        checks.akuma()
        for mode in MODES:
            old=ARM/mode/'link/src'
            final=ALIGNED/mode/'link/src'
            for n in ['nes_savefile.c','fpga.c','ccsbcs.c','ff.c','rle.h','nes_diag_runtime.h']:
                assert (old/n).read_bytes()==(final/n).read_bytes()
            files={s:slots.run(mode,s,d) for s,d in slots.CASES}
            assert files==json.loads((OUT/f'saves/{mode}-slots.json').read_bytes())
            assert banks.check(mode)==json.loads((OUT/f'saves/{mode}.json').read_bytes())
            test=[names.menu(mode,'Café (K).nes','Café (K).nes'),names.menu(mode,'한글.nes','ALIAS~1.NES')]
            names.guards(mode)
            assert test==json.loads((OUT/f'saves/{mode}-names.json').read_bytes())['menu']
            print('PASS linked',mode,flush=True)
        checks.archived()
    results=[dest/'targets.json',*(dest/'saves').glob('*.json')]
    assert len(results)==7
    for p in results:
        assert json.loads(p.read_bytes())==json.loads((OUT/p.relative_to(dest)).read_bytes())
    proof={m:sha((ALIGNED/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in MODES}
    (dest/'matched.json').write_text(json.dumps(proof,indent=2)+'\n')
    print('PASS',ALIGNED.name,proof,flush=True)


if __name__=='__main__':
    if sys.argv[1:]==['--repeat']:
        ALIGNED=OUT/'repeat'
    else:
        assert not sys.argv[1:]
    main()
