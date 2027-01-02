# SPDX-License-Identifier: MIT
"""Decode captured D2 stamps and final ACK bins for the 1489 TMNT build."""
from arm_fps1489 import OUT
from measure_fps1488 import summary,unpack_from,Path,sys,json

MS=32768/84000

def phases(dat,n):
    groups={}
    for i,name in enumerate(('normal','over60')):
        a=unpack_from('<9I',dat,392+36*i)
        count=a[0]
        assert all(v<=count for v in a[1:4])
        def avg(v,scale=1):
            return round(v*scale/count,4) if count and v!=65535 else None
        groups[name]=dict(frames=count,seal_ack_ms=round(a[7]*256/84000/count,4) if count else None,
                          borrowed=avg(a[8]&65535),pending=avg(a[8]>>16))
        for j,stage in enumerate(('offer_read','release_start','start_offer')):
            valid=a[1+j]
            assert a[4+j]<=126*valid
            groups[name][stage]=dict(valid=valid,ms=round(a[4+j]*MS/valid,4) if valid else None)
    assert sum(a['frames'] for a in groups.values())==n
    peaks=[]
    for i in range(12):
        gap,ident,rx,plan,out,first,stamp,prior=unpack_from('<8I',dat,7040+i*32)
        if not gap:continue
        seal,page,rows=unpack_from('<3I',dat,7464+i*12)
        assert gap==rx+plan+out and stamp<1<<21
        signed=first-(1<<32) if first>>31 else first
        def ms(t):return round(t/84000,4)
        def decode(j):
            v=(stamp>>(7*j))&127
            return None if v==127 else round(v*MS,4)
        valid=page&0xf000c000==0xd0008000
        peaks.append(dict(bin=i,frame=ident&65535,gap=ms(gap),rx=ms(rx),plan=ms(plan),out=ms(out),
            first_read=ms(signed),release_start=decode(1),start_offer=decode(2),offer_read=decode(0),
            seal_ack=ms(seal),map_rows=rows&255,observed_dma=page&16383 if valid else None,
            probes=(page>>16)&4095 if valid else None))
    return dict(groups=groups,peaks=peaks)

def read(index):
    row=summary(1489,index)
    tag='1489'+(f' ({index})' if index else '')
    dat=(Path.home()/'Downloads'/f'nes-frame-debug{tag}.bin').read_bytes()
    row['timing']=phases(dat,row['frames'])
    print(row['timing']['groups'])
    return row

if __name__=='__main__':
    (OUT/'physical1489.json').write_text(json.dumps([read(i) for i in range(int(sys.argv[1]) if len(sys.argv)>1 else 3)],indent=2))
