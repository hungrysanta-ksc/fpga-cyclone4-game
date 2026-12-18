# SPDX-License-Identifier: MIT
"""Measure displayed frames separately from generated pictures and take a no-input reference."""
from pathlib import Path
import struct
from itertools import groupby
import re
from decode_cart1155 import decode

def physical(path,edition=1301,suffix=' (1)'):
    def read(kind):
        ext='bin' if kind in ('frame','stop') else 'txt'
        return (path/f'nes-{kind}-debug{edition}{suffix}.{ext}').read_bytes()
    last=dict(field.split('=',1) for field in read('game-last').decode().split())
    assert last['id']=='a7' and last['crc']=='0602f982'
    assert last['start']==last['stop']==last['base']=='1'
    assert last['err']==last['rom']==last['video']=='0' and last['rt']=='1'
    times={key:int(ms) for key,ms in re.findall(r'stage=(\w+) .*?elapsed_ms=(\d+)',read('progress').decode('ascii','replace'))}
    span=times['DISPLAY_STOPPED']-times['DISPLAY_NEXT']
    assert span>=60000 and times['DISPLAY_STOPPED']<=times['STOP_DONE']<=times['MENU_PREPARED']
    stop=read('stop')
    assert len(stop)==328 and stop[-4:]==bytes([1,1,1,0])
    frame=read('frame')
    assert len(frame)==7616 and struct.unpack_from('<I',frame,4)[0]==edition
    n,a,b=map(int,(last['frames'],last['w1'],last['w2']))
    assert n>=a+b
    result=dict(edition=edition,board=last['id'],rom_crc32=last['crc'],run_ms=60000,
                display_transition_span_ms=span,frames=n,frames_1_30=a,frames_30_60=b,
                fps=[round(n/60,4),round(a/29,4),round(b/30,4)],
                generation=int(last['gen']),rt=1,rx=int(last['rx']),stop=True,menu_prepared=True)
    if edition==1301:
        assert frame[:4]==b'DM61' and not any(frame[8:])
        result['detail']=None
    else:
        d=decode(frame)
        assert d['frames']==n and d['generation']==result['generation']
        result['detail']=d
        # Byte clocks alone for the display and receiver host transactions.
        # This excludes chip select, transfer setup, driver and overlap.
        size=sum(d['transfers'][op]['bytes'] for op in 'D0 D1 D2 D3 E0 E1 E8 E9 EA'.split())
        result['host_bytes']=size
        result['wire_ms_per_display_at_2625000']=round(size*8000/(2625000*n),4)
    return result


def fragments(ctrl,mask,oam):
    """Estimate 181 rank runs from static OAM, not mid-frame PPU fetches."""
    assert len(oam)==256
    if not mask&16:
        return 0
    height=16 if ctrl&32 else 8
    lines=[[] for _ in range(232)]
    for i in range(0,256,4):
        y,tile,attr,x=oam[i:i+4]
        for row in range(max(y+1,8),min(y+1+height,232)):
            if len(lines[row])<8:
                part=(row-y-1)//8
                lines[row].append((y+1+part*8,tile,attr,x))
    last=[None]*8
    count=0
    for line in lines:
        for i,identity in enumerate(line):
            if identity!=last[i]:
                count+=1
                last[i]=identity
    return count


def reference(path):
    data=(path/'attract.trace').read_text().splitlines()
    rows=[list(map(int,line.split())) for line in data[::2]]
    obj=[fragments(int(c),int(m),bytes.fromhex(o)) for c,m,o in (line.split() for line in data[1::2])]
    assert len(obj)==len(rows)
    assert all(int(c)&32 for c,m,_ in (line.split() for line in data[1::2]) if int(m)&16)
    assert [x[0] for x in rows]==list(range(1,3601))
    def stats(data):
        counts=[obj[row[0]-1] for row in data]
        return dict(pairs=len(data),estimated_over_128=sum(n>128 for n in counts),estimated_peak=max(counts),
                    screen_changed=sum(bool(p) for _,p,*_ in data),
                    mean_changed_pixels=round(sum(x[1] for x in data)/len(data),2),
                    nametable_changed=sum(bool(x[2]) for x in data),
                    oam_changed=sum(bool(x[3]) for x in data),
                    palette_changed=sum(bool(x[4]) for x in data),
                    screen_and_oam_changed_nt_palette_equal=sum(bool(p and not nt and o and not pal)
                                                       for _,p,nt,o,pal in data))
    over=[n>128 for n in obj]
    longest=max((len(list(group)) for k,group in groupby(over) if k),default=0)
    return dict(samples=len(obj),overflow=sum(over),longest_overflow_run=longest,all=stats(rows[1:]),first=stats(rows[1:1800]),second=stats(rows[1800:]))


if __name__=='__main__':
    import sys,json
    print(json.dumps(physical(Path(sys.argv[1]),int(sys.argv[2]),sys.argv[3] if len(sys.argv)>3 else ''),indent=2))
