# SPDX-License-Identifier: MIT
"""Run the shipped SNES clients on a common exercise with actual split lines."""
from unittest.mock import patch
import sys,json
import receiver1458 as client
import lag_recv1456 as ref

OUT=client.OUT
rx=ref.rx


def dump(path,program):
    path.mkdir(exist_ok=True,parents=True)
    (path/client.HEX).write_bytes(b''.join(b'%02x\n'%v for v in program))
    return path/client.HEX


def exercise(name,arm,feed,output,digest,wanted,source='split1458',mask_stream=True,cut=129):
    dest=OUT/name/source
    offsets={y:i for i,y,*rest in ref.rows(output[0][1])}
    results={}
    for tag,data,n in [('old',client.prior(name)[1],1),('new',client.program(name,raw=True),2)]:
        path=dump(dest/tag,data)
        for mask in ([0,2] if n==1 else [0,2,16,18]):
            profile=n,mask,cut,offsets[cut],mask_stream
            with patch.object(rx,'lua',ref.lua),patch.object(rx.c,'PROGRAM',path),patch.object(rx,'verify',ref.verify):
                record=rx.invoke(path.parent/f'run{mask}',name,feed,output,digest,profile,wanted)
            key=f'{tag}{mask}'
            results[key]=record
            print(name,key,record['show_lines'],record['errors'],flush=True)
    assert results['old2']['rgb_sha256']==results['new18']['rgb_sha256']
    for k in ('new0','new2','new16'):
        assert results[k]['rgb_sha256']==results['old0']['rgb_sha256']
    assert max(results['new0']['show_lines'])<=246
    (dest/'summary.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    arm=client.PROBES/'nes-window1458/candidate'
    args=ref.inputs(arm)
    from receiver1458_menu import inventory
    for name in sys.argv[1:] or [r['representative'] for r in inventory().values()]:
        exercise(name,arm,*args)
