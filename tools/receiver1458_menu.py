# SPDX-License-Identifier: MIT
"""Exercise both banks and STOP for every distinct receiver binary."""
import json
from unittest.mock import patch
import hdma1456_menu as menu
import receiver1458 as client
from receiver1458_test import dump


def inventory(raw=True):
    results={}
    for name in ['mn4','x5u','m4b']+list(client.AUDIT):
        for mode in ['release','debug']:
            prog=client.program(name,mode,raw)
            key=client.digest(prog)
            record=results.setdefault(key,dict(representative=name,mode=mode,profiles=[]))
            row=f'{name}-{mode}'
            if row not in record['profiles']:
                record['profiles'].append(row)
    return results


def run():
    rows=inventory()
    for digest,row in rows.items():
        name=row['representative']
        target=client.OUT/name/'rawmenu'
        dump(target,client.program(name,row['mode'],True))
        with patch.object(menu,'DEST',target):
            row['cases']=[menu.run(target,g,stop) for g,stop in ((1,False),(2,False),(2,True))]
        assert all(t['program']==digest for t in row['cases'])
        print('PASS',name,len(row['profiles']),flush=True)
        (target/'summary.json').write_text(json.dumps(row,indent=2))
        (client.OUT/'rawmenus.json').write_text(json.dumps(rows,indent=2))

if __name__=='__main__':run()
