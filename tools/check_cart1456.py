# SPDX-License-Identifier: MIT
"""Check the unchanged board selection and both LAG slots, then replay stored scenes."""
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile
import check_cart1455 as prior
import regress_cart1455 as regress
from prepare_cart1456 import ARM,BASE,PRIOR,GAMES,OUT,MODES,rom


def test(name):
    check=prior.check
    check.BASE=BASE
    if name=='routes':
        for mode in MODES:
            with ZipFile(PRIOR/'handoff'/f'NES-1455-{mode.upper()}-SD-ROOT.zip') as z:
                installed=set(json.loads(z.read('manifest.json'))['files'])
            result=check.routes(ARM,mode,installed,baseline=BASE,replacements={})
            (ARM/f'{mode}-routes.json').write_text(json.dumps(result))
            print(mode,result)
    elif name=='retained':
        check.retained(ARM)
    elif name=='battle':
        with patch.multiple(regress,BASE=BASE,ARM=ARM,OUT=OUT):
            regress.lag()
    elif name=='lag':
        with patch.multiple(check.linked,GAMES=GAMES,rom=rom):
            check.linked.check(ARM,name,trace=True)
        with patch.object(prior,'ARM',ARM):
            for side in ['a','b']:prior.slots('lag-'+side)
    else:
        raise ValueError(name)
    print('PASS',name,flush=True)


if __name__=='__main__':
    for name in sys.argv[1:] or ['routes','retained','lag','battle']:test(name)
