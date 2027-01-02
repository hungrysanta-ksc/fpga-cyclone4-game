# SPDX-License-Identifier: MIT
"""Cocoron console baseline, optional Mesen control, and MS first-offer timing."""
from pathlib import Path
from struct import unpack_from, pack_into
import json, sys
from decode_cart1155 import decode
from prepare_fps1461 import OUT
from nes_library1458 import rom

def ms_run(raw, board=0x8f):
    data=bytearray(raw)
    if board not in (0x85,0x8f) or unpack_from('<II',data) not in ((0x3531425a,1461),(0x3531425a,1462)):
        raise ValueError('requires 1461/1462 MS run, not movement mode')
    # 1428 has the same per-slot timing fields without the grouped check.
    pack_into('<I',data,4,1428)
    ages=[]
    for i in range(12):
        offset=4*(1866+i*3+2)
        value,=unpack_from('<I',data,offset)
        pack_into('<I',data,offset,value&255)
        vals=[value>>s&255 for s in (16,8,24)]
        if max(vals)>127:raise ValueError('invalid D2 interval')
        ages.append(vals)
    result=decode(data,board=board)
    for p in result['peaks']:
        slot=p['slot']
        p['frame_start_bin_s']=5*slot
        ticks=ages[slot]
        # Missing and saturated intervals use 127. A completely empty
        # extension could also mean that fewer than three D2s were sent.
        p['input_bounds_ms']={k:None if v==127 or not any(ticks) else
            [round(max(v-1,0)*32768/84000,4),round((v+1)*32768/84000,4)]
            for k,v in zip(('geometry_release_to_capture','capture_to_offer','offer_to_read'),ticks)}
    return result

def baseline(folder):
    data=bytearray((folder/'nes-frame-debug1459 (3).bin').read_bytes())
    assert unpack_from('<I',data,4)==(1459,)
    ref=json.loads((Path(__file__).resolve().parents[1]/'analysis/nes-fps1460.json').read_bytes())
    r,=[x for x in ref['runs'] if x['crc']=='c913299c']
    pack_into('<I',data,4,1430)
    d=decode(data,board=0x8f)
    assert r['acks']==d['frames'] and r['d0_calls']==d['transfers']['D0']['calls']
    # Format check only, inject 2/5/3 ticks at the existing peak offsets.
    pack_into('<I',data,4,1461)
    for i in range(12):pack_into('<I',data,4*(1868+i*3),0x03020538)
    test=ms_run(data)
    assert len(test['peaks'])==12 and all(
        p['tile_probe']['map_rows']==56 and list(p['input_bounds_ms'].values())==
        [[0.3901,1.1703],[1.5604,2.3406],[0.7802,1.5604]] for p in test['peaks'])
    costs={}
    for op in ('D1','D2','D3','E1','E9','EA'):
        n=d['transfers'][op]['bytes']
        costs[op]=dict(bytes=n,wire_only_ms_saved_per_ack=round(n*8/5250/d['frames'],4))
    deltas=[p['first_d1_relative_ms'] for p in d['peaks']]
    return dict(edition=1459,console=r,grouped_samples=len(deltas),
                first_d1_relative_ms=[min(deltas),max(deltas)],fixed_count_wire_model=costs)

def reference():
    from probe_surom1085 import run_script
    path=rom(0xc913299c)
    trace=run_script('cocoron',path,'cadence1419',OUT)
    rows=[list(map(int,x.split())) for x in trace.splitlines()]
    hz=1789773
    assert len(rows)==3620 and rows[-1][2]>=60*hz and all(
        r[:2]==[i,i+1] and (not i or r[2]-rows[i-1][2] in (29780,29781)) for i,r in enumerate(rows))
    def sample(start,end):
        block=[r for r in rows if start*hz<=r[2]<end*hz]
        return dict(start=start,end=end,source_frames=len(block),
                    changed_256x224=sum(r[6]!=0 for r in block))
    return [sample(0,60),sample(25,60)]

if __name__=='__main__':
    if len(sys.argv)>1:
        for name in sys.argv[1:]:
            print(json.dumps(ms_run(Path(name).read_bytes()),indent=2))
    else:
        result=dict(baseline=baseline(Path.home()/'Downloads'),mesen=reference())
        (OUT/'control.json').write_text(json.dumps(result))
        print(result['mesen'],result['baseline']['first_d1_relative_ms'])
