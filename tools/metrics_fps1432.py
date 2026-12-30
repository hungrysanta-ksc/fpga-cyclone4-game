# SPDX-License-Identifier: MIT
"""Measure DQ4 restores by slot. Keep missing samples distinct from a measured zero."""
import json
from pathlib import Path
import re
from struct import unpack_from
import sys

from analyze_dq4_movement1061 import HEADER
from metrics_fps1431 import measure as decode, self_test, DM61_BYTES, TRAFFIC
from slots_fps1432 import IDENTITY, inputs


def measure(data, expected_identity=None):
    if len(data)<HEADER.size:
        raise ValueError('truncated DM61 header')
    _,edition,slot,*_=HEADER.unpack_from(data)
    if edition in (1432,1433,1434,1435,1436,1437,1438) and len(data)!=DM61_BYTES+TRAFFIC.size:
        raise ValueError('expected a full DQ41 recording')
    return decode(data, expected_identity)


def sessions(folder):
    _,banks=inputs(folder)
    item=[]
    for i,suffix in enumerate(('', ' (1)'),1):
        frame,progress,stop=[(folder/('nes-'+k+'-debug1431'+suffix+ext)).read_bytes()
                             for k,ext in (('frame','.bin'),('progress','.txt'),('stop','.bin'))]
        stamps={}
        # Circular file. Earlier segments from before LOAD can follow the last STOP.
        events=re.findall(rb'DEBUG1431 seq=(\d+) stage=(\w+) (\d+)/(\d+) elapsed_ms=(\d+)',progress)
        for _,name,a,b,t in sorted(events,key=lambda entry:int(entry[0])):
            stamps[name.decode()]=[int(a),int(b),int(t)]
        assert stamps['DISPLAY_STOPPED'][:2]==list(unpack_from('<III',stop)[::2])
        assert stamps['STOP_DONE'][:2]==[0,0] and stamps['MENU_PREPARED'][:2]==[65536,65536]
        meta=dict(display_session_ms=stamps['DISPLAY_STOPPED'][2]-stamps['DISPLAY_NEXT'][2],
                  stop_and_menu=True)
        if i==1:
            result=measure(frame,IDENTITY[1])
            assert result['show']['count']==result['final_ack']['count']==159
            meta['movement']=result
        else:
            assert len(frame)==DM61_BYTES+TRAFFIC.size
            assert HEADER.unpack_from(frame)==(0x31364d44,1431,0,IDENTITY[2][0],*IDENTITY[2][2:],0,0,0,0)
            assert not any(frame[24:])
            meta.update(movement=None,matched_save=banks['2a'],reason='1431 slot 1 gate excluded 2a')
        item.append(meta)
    last=sorted((folder.glob('nes-game-last-debug1431*.txt')))
    unique=set(f.read_bytes() for f in last)
    assert len(last)==3 and len(unique)==2
    assert all(all(field in data.split() for field in (b'id=84',b'crc=9ac62bb9',b'err=0',b'stop=1',
               b'base=1',b'menu=PREPARED_RESET_HELD')) for data in unique)
    return dict(sessions=item,unique_game_reports=len(unique),decoder=self_test())


if __name__=='__main__':
    if len(sys.argv)>1:
        report=[measure(Path(f).read_bytes()) for f in sys.argv[1:]]
    else:
        report=sessions(Path.home()/'Downloads')
    print(json.dumps(report,indent=2))
