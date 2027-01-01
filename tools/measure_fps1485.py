# SPDX-License-Identifier: MIT
"""Read elapsed time from the final RUN and cross-check STOP and queue counters."""
from pathlib import Path
from struct import unpack_from
import re,json

def measure():
    d=Path.home()/'Downloads'
    def read(n,ext='txt'):return (d/f'nes-{n}-debug1484.{ext}').read_bytes()
    h=dict(v.split('=') for v in read('game-last').decode().split())
    f=read('frame','bin')
    s=read('stop','bin')
    progress=read('progress').decode().splitlines()
    assert h['crc']=='a86bdda9' and h['id']=='7c' and h['stop']=='1' and h['video']==h['err']=='0'
    assert h['rt']=='1' and h['rx']==h['plan']=='0'
    assert h['menu']=='PREPARED_RESET_HELD' and int(h['io'].split('/')[0])-int(h['io'].split('/')[1]) in (0,1)
    magic,version,frames,last,clock,failed,partial,generation=unpack_from('<8I',f)
    assert (magic,version,frames,generation,failed)==(0x3531425a,1484,int(h['frames']),int(h['gen']),0)
    ms=sum(unpack_from(f'<{frames}H',f,3008))*2048/84000
    assert abs(ms-last*10)<12 and len(f)==7616 and len(s)==328
    stages=[m.groups() for line in progress if (m:=re.match(r'DEBUG1484 seq=\d+ stage=(\w+) (\d+)/(\d+) elapsed_ms=(\d+)',line))]
    end=max(i for i,x in enumerate(stages) if x[0]=='DISPLAY_STOPPED')
    assert tuple(map(int,stages[end][1:3]))==unpack_from('<III',s)[::2]
    assert [v[0] for v in stages[end-1:end+3]]==['DISPLAY_NEXT','DISPLAY_STOPPED','STOP_START','STOP_DONE']
    assert stages[-1][:3]==('MENU_PREPARED','65536','65536')
    from itertools import accumulate
    gaps=[v*2048/84000 for v in unpack_from(f'<{frames}H',f,3008)]
    times=list(accumulate(gaps))
    assert len(gaps)<(len(f)-3008)//2 and abs(times[-1]-ms)<0.01
    windows={}
    for lo,hi in [(0,60),(8,60),(10,60)]+[(i,i+5) for i in range(0,60,5)]:
        g=[gap for gap,t in zip(gaps,times) if lo*1000<=t<hi*1000]
        windows[f'{lo}-{hi}']=dict(frames=len(g),fps=round(len(g)/(hi-lo),3),
              max_ms=round(max(g),3),over60=sum(v>60 for v in g))
    assert sum(windows[f'{i}-{i+5}']['frames'] for i in range(0,60,5))==frames
    return dict(windows=windows,frames=frames,generation=generation,last_ack_ms=last*10,ack_ring_ms=round(ms,3),
        display_session_ms=int(stages[end][-1])-int(stages[end-1][-1]),io=h['io'],video_error=0,
        failed_transfers=failed,menu=h['menu'])

if __name__=='__main__':print(json.dumps(measure()))
