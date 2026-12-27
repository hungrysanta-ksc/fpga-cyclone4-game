# SPDX-License-Identifier: MIT
"""Check US Contra video cadence in emulated time against the hardware ACK ledger."""
import hashlib, json, sys
from pathlib import Path
from zlib import crc32
from contra1412 import ROM_SHA
from probe_surom1085 import run_script, MESEN, ROOT
OUT=ROOT.parent/'probes/nes-window1419'
ROM=Path.home()/'Downloads/frame/Contra (U) [!].nes'

def capture(key):
    assert hashlib.sha256(ROM.read_bytes()).hexdigest()==ROM_SHA
    OUT.mkdir(exist_ok=True)
    assert not (OUT/(key+'.trace')).exists()
    trace=run_script(key,ROM,'cadence1419',OUT,disable_db=True)
    print(key,len(trace.splitlines()),trace.splitlines()[:2],trace.splitlines()[-1])

HZ=1789773

def report():
    traces=[(OUT/(k+'.trace')).read_bytes() for k in ('pc01','pc02')]
    assert traces[0]==traces[1]
    rows=[list(map(int,x.split())) for x in traces[0].splitlines()]
    assert len(rows)==3620 and all(r[:2]==[i,i+1] and r[3:5]==[240,0] and
        0<=r[6]<=57344 and (not i or r[2]-rows[i-1][2] in (29780,29781)) for i,r in enumerate(rows))
    assert rows[-1][2]>=60*HZ and hashlib.sha256(ROM.read_bytes()).hexdigest()==ROM_SHA
    ref=json.loads((ROOT/'analysis/nes-hardware1418.json').read_bytes())
    assert ref['crc']==f'{crc32(ROM.read_bytes()):08x}' and len(ref['runs'])==4
    def section(start,stop):
        block=[r for r in rows if start*HZ<=r[2]<stop*HZ]
        duration=stop-start
        hw=[sum(r['five_second_acks'][start//5:stop//5]) for r in ref['runs']]
        assert start%5==stop%5==0
        changed=sum(r[6]>0 for r in block)
        return dict(source_frames=len(block),source_fps=round(len(block)/duration,5),
            crop_updates=changed,crop_updates_per_s=round(changed/duration,5),
            full_updates=sum(r[5]>0 for r in block),
            crop_updates_min64=sum(r[6]>=64 for r in block),
            min_pixels=min(r[6] for r in block),
            every_second_frame_updates=[sum(r[7]>0 for r in block if r[0]%2==k) for k in (0,1)],
            hardware_acks=hw,hardware_fps=round(sum(hw)/len(hw)/duration,5))
    windows={f'{a}-{b}':section(a,b) for a,b in [(0,60),(15,25)]+[(k,k+5) for k in range(0,60,5)]}
    assert windows['0-60']['hardware_acks']==[r['frames'] for r in ref['runs']]
    transitions=[]
    for start in (650,2968):
        assert rows[start-1][8] and not rows[start][8]
        end=next(i for i in range(start,len(rows)) if rows[i][8])
        following=next(i for i in range(end,len(rows)) if not rows[i][6])
        transitions.append(dict(first_solid=start,first_nonuniform=end,ms=round(1000*(rows[end][2]-rows[start][2])/HZ,3),
            uniform_color_changes_inside=sum(r[6]>0 for r in rows[start+1:end]),
            solid_start_s=round(rows[start][2]/HZ,5),opens_s=round(rows[end][2]/HZ,5),
            consecutive_changes=following-end,min_changed_pixels=min(r[6] for r in rows[end:following])))
    result=dict(rom_sha256=ROM_SHA,mesen_sha256=hashlib.sha256(Path(MESEN).read_bytes()).hexdigest(),
        trace_sha256=hashlib.sha256(traces[0]).hexdigest(),identical_runs=2,cpu_hz=HZ,
        note=['Mesen endFrame in NTSC emulated time. One complete source frame per event.',
              'Pixel comparisons cover 256x224, lines 8..231. The first frame counts as an update.',
              'Hardware counts completed display ACKs including repeats. Time origins are independent.',
              'The two every-second counts each compare with two frames earlier across the bin boundary.'],
        windows=windows,transitions=transitions)
    (ROOT/'analysis/nes-cadence1419.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
    print(windows['0-60'],windows['15-25'],windows['55-60'],transitions)

if __name__=='__main__':
    if len(sys.argv)==1:report()
    for arg in sys.argv[1:]:capture(arg)
