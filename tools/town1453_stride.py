# SPDX-License-Identifier: MIT
"""Present every second actual PPU frame at a 30 Hz target cadence.

Replay 103 and 103 to initialize both VRAM banks. Then present captured
frames 105 and 107 in that order. Additional controls hold the destination
for both banks so that left and up are comparable even when only two real
positions are available. No interpolation or host time based FPS estimate.
"""
from town1453_arm import OUT, OLD, worker, patch, play
import sys,json

STEPS={
    'up_steps':(103,103,105,107),
    'up_even':(104,104,106,106),
    'up_odd':(105,105,107,107),
    'up_aligned':(103,103,105,105),
    'left_even':(148,148,150,150),
    'left_odd':(147,147,149,149),
}


def run(tag='base'):
    arm=OLD.parent/'column' if tag=='base' else OUT.parent/tag
    samples={}
    for root,first,n in [(OUT,103,5),(OLD,147,4)]:
        with patch.object(worker,'OUT',root):
            for k in range(n):
                samples[first+k]=worker.load(k)
    baseline=json.loads((OUT/'base-stride.json').read_bytes()) if tag!='base' else {}
    report={}
    for name,seq in STEPS.items():
        result=report[name]=dict(sequence=seq)
        for mode in ('release','debug'):
            r=result[mode]=play(arm,mode,[samples[k] for k in seq])
            assert r['pixels_sha256']==result['release']['pixels_sha256']
            if baseline:
                assert baseline[name][mode]['pixels_sha256']==r['pixels_sha256']
            print(name,mode,'map',r['warm_map_bytes'],'tiles',sum(x['tiles'] for x in r['traffic'][2:]),
                  'wire',sum(x['payload'] for x in r['traffic'][2:]),
                  'arm',sum(r['arm_instructions'][2:]),flush=True)
    (OUT/(tag+'-stride.json')).write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':run(*sys.argv[1:])
