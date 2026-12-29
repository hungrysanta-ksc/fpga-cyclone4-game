# SPDX-License-Identifier: MIT
"""Keep the full 60 second window separate from the capped long-run gap record."""
from pathlib import Path
from itertools import accumulate
from collections import Counter
from hashlib import sha256
from statistics import mean
import re,json,struct
from decode_cart1155 import decode,ack_cycles
from prepare_cart1455 import OUT,PRIOR


def measure(long):
    src=Path.home()/'Downloads'
    suffix=' (1)' if long else ''
    files={k:(src/f'nes-{k}-debug1454{suffix}.{e}').read_bytes()
           for k,e in [('frame','bin'),('progress','txt'),('stop','bin'),('game-last','txt')]}
    last=dict(v.split('=') for v in files['game-last'].decode().split())
    assert last['id']=='c8' and last['crc']=='5106b981' and last['menu']=='PREPARED_RESET_HELD'
    assert last['stop']==last['base']==last['start']=='1' and int(last['long'])==long
    stops=re.findall(rb'seq=(\d+) stage=DISPLAY_STOPPED (\d+)/(\d+) elapsed_ms=(\d+)',files['progress'])
    seq,n,c,stop=max(stops,key=lambda x:int(x[0]))
    assert (int(n),int(c))==struct.unpack_from('<III',files['stop'])[::2]
    starts=re.findall(rb'seq=(\d+) stage=DISPLAY_NEXT .*?elapsed_ms=(\d+)',files['progress'])
    start=max((int(a),int(b)) for a,b in starts if int(a)<int(seq))[1]
    assert b'stage=MENU_PREPARED 65536/65536' in files['progress']
    data=bytearray(files['frame'])
    assert struct.unpack_from('<II',data)==(0x3531425a,1454) and len(data)==7616
    struct.pack_into('<I',data,4,1430)
    d=decode(data,board=0xc8)
    frames=d['frames']
    rt=d['runtime']
    assert frames==int(last['frames']) and d['generation']==int(last['gen'])
    assert not d['failed'] and d['truncated']==long and d['partial']
    assert rt['result']==int(last['rt'])==(5 if long else 1)
    assert last['io']==f"{rt['sent']}/{rt['retired']}"
    assert d['transfers']['EA']['calls']==frames
    gaps=[x/84000 for x in ack_cycles(data,frames,1430)]
    ends=[t/1000 for t in accumulate(gaps)]
    probes=d['peaks']
    for x in probes:
        if x['frame']<=len(gaps):
            assert abs(gaps[x['frame']-1]-x['gap_ms'])<.05
    ev=dict(files={k:sha256(v).hexdigest() for k,v in files.items()},last=last,
            frames=frames,last_ack_ms=d['last_ack_ms'],runtime=rt,stop_seq=int(seq),
            display_next_to_stop_ms=int(stop)-start,ack_samples=len(gaps),partial=True,
            intervals_through_s=round(ends[-1],4),truncated=long,
            vblank_approx_excluding_start=Counter(round(g/16.64) for g in gaps[1:]),
            over60_samples=sum(g>60 for g in gaps[1:]),transfer_errors=d['failed'],
            phases=d['phases'],transfers=d['transfers'],
            peaks=[[round(ends[i],4),round(gaps[i],3)] for i in sorted(range(1,len(gaps)),key=lambda i:-gaps[i])[:8]],
            samples=[dict(frame=q['frame'],gap=q['gap_ms'],map_rows=q['tile_probe']['map_rows'],
                        to_commit=q['to_commit_ms'],plan=q['commit_to_seal_ms'],
                        seal_wire=q['seal_entry_to_wire_done_ms'],final=q['wire_done_to_ack_ms']) for q in probes])
    if long:
        e8=data[2988:3008]
        assert e8.hex()=='00d7048000000000000000000000040000000015'
        crc=0
        for v in e8[1:19]:
            crc^=v
            for _ in range(8):crc=(crc<<1&255)^(7 if crc&128 else 0)
        assert crc==e8[-1]
        # SPI DMA uses the same TX/RX space. The initial zero span is evidence
        # consistent with 21 compact BG records, not a captured TX packet.
        rz=data[2700:2948]
        erased=len(rz)-len(rz.lstrip(b'\0'))
        assert erased==155 and rt['sent']==rt['retired']==32748 and rt['batches']==1
        assert rt['plan_generation']==3591 and rt['plan_error']==4 and rt['sink_error']==5
        ev.update(e8=e8.hex(),host_first=e8[14],nes_first=e8[15],rx_zero_prefix=erased,
                  through_last_ack_fps=round(1000*frames/d['last_ack_ms'],4))
    else:
        assert len(ends)==frames and abs(ends[-1]*1000-d['last_ack_ms'])<10 and 59.9<=ends[-1]<=60
        bins=[]
        for start in range(0,60,5):
            here=[g for g,t in zip(gaps,ends) if start<=t<start+5]
            bins.append(dict(start=start,acks=len(here),fps=len(here)/5,max_ms=round(max(here),3),
                             over60=sum(g>60 for g in here)))
        assert sum(r['acks'] for r in bins)==frames
        ev.update(fps=round(frames/60,4),bins_by_ack=bins,duration_s=60)
    return ev


if __name__=='__main__':
    before=json.loads((PRIOR/'hardware.json').read_bytes())
    data=dict(base=dict(frames=before['frames'],over60=before['over60'],peak=before['peaks'][0]),
              normal=measure(False),long=measure(True))
    OUT.mkdir(exist_ok=True)
    (OUT/'hardware.json').write_text(json.dumps(data,indent=2)+'\n')
    for k,v in data.items():
        print(k,v['frames'],v.get('fps'),v.get('through_last_ack_fps'),v.get('intervals_through_s'))
        if 'bins_by_ack' in v:print(v['bins_by_ack'])
