# SPDX-License-Identifier: MIT
"""Read elapsed time from the final RUN and cross-check STOP and queue counters."""
from pathlib import Path
from struct import unpack_from
import re,json

def measure():
    d=Path.home()/'Downloads'
    def read(n,ext='txt'):return (d/f'nes-{n}-debug1483.{ext}').read_bytes()
    h=dict(v.split('=') for v in read('game-last').decode().split())
    f=read('frame','bin')
    s=read('stop','bin')
    progress=read('progress').decode().splitlines()
    assert h['crc']=='a86bdda9' and h['id']=='7c' and h['stop']=='1' and h['video']=='5'
    assert h['rt']=='5' and h['rx']==h['sink']==h['plan']=='0'
    assert h['menu']=='PREPARED_RESET_HELD' and h['io'].split('/')[0]==h['io'].split('/')[1]
    magic,version,frames,last,clock,failed,partial,generation=unpack_from('<8I',f)
    assert (magic,version,frames,generation,failed)==(0x3531425a,1483,int(h['frames']),int(h['gen']),0)
    ms=sum(unpack_from(f'<{frames}H',f,3008))*2048/84000
    assert abs(ms-last*10)<12 and len(f)==7616 and len(s)==328
    stages=[m.groups() for line in progress if (m:=re.match(r'DEBUG1483 seq=\d+ stage=(\w+) (\d+)/(\d+) elapsed_ms=(\d+)',line))]
    end=max(i for i,x in enumerate(stages) if x[0]=='DISPLAY_STOPPED')
    assert tuple(map(int,stages[end][1:3]))==unpack_from('<III',s)[::2]
    assert [v[0] for v in stages[end-1:end+3]]==['DISPLAY_NEXT','DISPLAY_STOPPED','STOP_START','STOP_DONE']
    assert stages[-1][:3]==('MENU_PREPARED','65536','65536')
    return dict(frames=frames,generation=generation,last_ack_ms=last*10,ack_ring_ms=round(ms,3),
        display_session_ms=int(stages[end][-1])-int(stages[end-1][-1]),io=h['io'],video_error=5,
        failed_transfers=failed,menu=h['menu'])

if __name__=='__main__':print(json.dumps(measure()))

def geometry():
    f=(Path.home()/'Downloads/nes-frame-debug1483.bin').read_bytes()
    counts=unpack_from('<6H',f,1568)
    rows=list(f[1580:1804])
    exc=list(unpack_from('<11I',f,1868))
    assert counts==(990,224,0,11,224,32) and set(r>>3 for r in rows)==set(range(30))
    assert [((e>>6)&8191)//33 for e in exc]==[46]*7+[174,178,183,220]
    return rows,exc
