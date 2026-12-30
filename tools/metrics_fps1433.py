# SPDX-License-Identifier: MIT
"""Summarize the 1432 hardware sample. Do not estimate slot 2 FPS from session duration."""
from collections import Counter
import json
from pathlib import Path
import re
from struct import unpack_from
import sys

from metrics_fps1431 import decode_recording, dt, timing, self_test
from metrics_fps1432 import measure
from slots_fps1432 import IDENTITY


def scan(folder, suffix, slot, edition=1432):
    def fetch(kind, ext):
        return (folder/f'nes-{kind}-debug{edition}{suffix}.{ext}').read_bytes()
    data=fetch('frame','bin')
    r=measure(data,IDENTITY[slot])
    assert r['edition']==edition and r['traffic_dq41']['invalid_intervals']==0
    last=fetch('game-last','txt').split()
    assert all(field in last for field in (b'id=84',b'crc=9ac62bb9',b'start=1',b'err=0',b'stop=1',
                                        b'base=1',b'menu=PREPARED_RESET_HELD',b'rt=1',b'rx=0',b'video=0'))
    events=re.findall(b'DEBUG'+str(edition).encode()+rb' seq=(\d+) stage=(\w+) (\d+)/(\d+) elapsed_ms=(\d+)',fetch('progress','txt'))
    stamps={key:(int(seq),int(a),int(b)) for seq,key,a,b,ms in sorted(events,key=lambda e:int(e[0]))}
    assert stamps[b'DISPLAY_STOPPED'][1:]==unpack_from('<III',fetch('stop','bin'))[::2]
    assert stamps[b'DISPLAY_STOPPED'][0]<stamps[b'STOP_DONE'][0]<stamps[b'MENU_PREPARED'][0]
    assert stamps[b'STOP_DONE'][1:]==(0,0) and stamps[b'MENU_PREPARED'][1:]==(65536,65536)
    rows=[row for row in decode_recording(data)[2] if 0<=row['at_ms']<5500]
    assert len(rows)==r['show']['count'] and rows[0]['direction']==(2 if slot==1 else 8)
    gaps=[]
    large=[]
    for a,b in zip(rows,rows[1:]):
        gap=b['at_ms']-a['at_ms']
        if gap>60:
            large.append(dict(at_ms=round(b['at_ms'],3),gap_ms=round(gap,3),
                              from_rows=a['dirty'],to_rows=b['dirty'],x=b['x'],y=b['y'],
                              ack_to_tile_ms=round(dt(b['tile'],a['final']),3) if b['tile'] is not None else None,
                              tile_to_seal_ms=round(dt(b['seal'],b['tile']),3) if b['tile'] is not None else None,
                              seal_to_show_ms=round(dt(b['show'],b['seal']),3)))
        gaps.append((gap, b['dirty']))
    r.update(stop_menu_ok=True,dirty_rows_histogram=dict(Counter(row['dirty'] for row in rows)),
             gaps_above_60ms=large,shortfall=165-len(rows),
             incoming_28_rows_ms=timing(gap for gap,n in gaps if n==28),
             incoming_other_rows_ms=timing(gap for gap,n in gaps if n!=28))
    return r


def main():
    if len(sys.argv)>1:
        print(json.dumps([measure(Path(f).read_bytes()) for f in sys.argv[1:]],indent=2))
        return
    folder=Path.home()/'Downloads'
    runs=[scan(folder,suffix,slot) for suffix,slot in (('',1),(' (1)',2),(' (2)',2))]
    previous=Path(__file__).resolve().parents[1]/'analysis/nes-fps1432.json'
    old=json.loads(previous.read_bytes())['measured_1431']['sessions'][0]['movement']
    assert old['identity']==runs[0]['identity']
    assert [row['show']['count'] for row in runs]==[159,161,162]
    assert all(r['show']['count']==r['final_ack']['count'] for r in runs)
    print(json.dumps(dict(physical_1432=runs,slot1_1431=old['show'],decoder=self_test()),indent=2))


if __name__=='__main__':
    main()
