"""Reject partial input before the output handoff and request full recovery."""
import argparse,json
from run_nes_bridge1200 import EarlyOracle,PROBES,attach
from pathlib import Path

def check(work, binary=None):
    refs=[json.loads(s)['request'] for s in (PROBES/'nes-consumer1196/phase1/arm-timeline.jsonl').read_text().splitlines()]
    result={}
    for fault in ('crc','stop'):
        arm=EarlyOracle(PROBES/'nes-input1195/linked-arm01',PROBES/'nes-board1194/late08/blocks0.txt',build=False,
            production=PROBES/'nes-input1195/link01/candidate/image.elf',capture_profile=PROBES/'nes-tail1199-rtl01/capture-ready0.txt')
        attach(arm,PROBES/'nes-tail1199-raw01',binary or work/'raw02')
        prev=arm.request(refs[0])
        req=dict(refs[1],fault=fault,start=max(prev['exit_clock'],refs[1]['start']))
        r=arm.request(req)
        result[fault]=dict(accepted_blocks=arm.index,no_commit=r['commit_d2'] is None,full_required=r['full_required'])
    assert result['stop']['accepted_blocks']>=3
    (work/'faults.json').write_text(json.dumps(result,indent=2))
    print(result)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('work',type=Path)
    p.add_argument('--arm',type=Path,help='Joined planner build to exercise')
    args=p.parse_args();check(args.work,args.arm)
