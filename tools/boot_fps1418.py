# SPDX-License-Identifier: MIT
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from prepare_fps1418 import OLD,OUT,RTL,TREE,program
import boot_fps1404 as boot
import json,functools
if __name__=='__main__':
    with patch.multiple(boot,PRIOR=OLD,OUT=OUT,RTL=RTL,TREE=TREE,program=functools.partial(program,offset=0x1a70)),ThreadPoolExecutor(4) as pool:
        data={str(n):list(pool.map(boot.boot,[(n,550,i*640) for i in range(16)])) for n in (3300,0)}
    (OUT/'phase.json').write_text(json.dumps(data,indent=2))
    for k,v in data.items():print(k,[r['stamps'][-1][-1] for r in v],v[0])
