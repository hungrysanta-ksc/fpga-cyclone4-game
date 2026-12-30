# SPDX-License-Identifier: MIT
"""Matched frame controls from actual captured Cat/Castlevania saves.

The four PPU raw planes and DMA payloads are unchanged. Inject loss of
only the channel-1 repeat count in Mesen through receiver1458_slots.
Keep the baseline tests and do not infer that a camera recording directly
reveals the bus condition. All outputs remain in the scene scratch tree.
"""
from unittest.mock import patch
import json
import sys

import receiver1458_slots as receiver
from scenes1458cpu import OUT, P, inputs


def investigate(game, name, key, cuts):
    pose = inputs(P/'nes-window1458/candidate', game, key)
    scroll = pose[1][0][1]
    rows = list(receiver.ref.rows(scroll))
    assert all(list(receiver.ref.rows(s)) == rows for _, s, _ in pose[1])
    results={}
    with patch.object(receiver, 'OUT', OUT/'cuts'),patch.object(receiver.source, 'inputs', return_value=pose):
        for cut in cuts:
            label=f'{key}y{cut}'
            index, = [i for i,r in enumerate(rows) if r[1]==cut]
            before = rows[index-1][-2:]
            after = rows[-1][-2:]
            delta = [(correct-old+period//2)%period-period//2
                     for old,correct,period in zip(before,after,(512,256))]
            receiver.exercise(1458, name, (game,key), cut, label, stream=True,
                              variants={'old0','old2','new0','new2','new16','new18'})
            report = json.loads((OUT/'cuts'/name/label/'progress.json').read_bytes())
            for variant in ('old0','new0','new2','new16'):
                assert not any(report[variant]['errors'])
            assert report['old2']['rgb_sha256']==report['new18']['rgb_sha256']
            assert all(report['old2']['errors'])
            results[cut] = dict(prior=before,final=after,projected_scroll_delta=delta,
                                pixel_errors={k:v['errors'] for k,v in report.items()},
                                ack_lines={k:v['show_lines'] for k,v in report.items()})
    (OUT/f'cuts-{key}.json').write_text(json.dumps(results,indent=2)+'\n')
    return results


if __name__=='__main__':
    key = sys.argv[1]
    name = 'x5u' if key in ('a','b','latest') else 'mn4'
    game = 'castle' if name=='x5u' else 'cat'
    investigate(game,name,key,[int(i) for i in sys.argv[2:]])
