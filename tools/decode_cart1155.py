"""Decode the last m5z RUN. Operation times overlap phases, never add the two."""
import json,struct,sys
from pathlib import Path
def decode(data):
    magic,edition,frames,last,clock,failures,partial,gen=struct.unpack_from('<8I',data)
    if len(data)!=7616 or magic!=0x3531425a or edition not in (1155,1156,1157,1158,1159):
        raise ValueError('not a completed m5z debug1155-1159 RUN')
    def ms(cycles):return round(cycles/84000,4) if clock else None
    def counters(base,names,wait=False):
        out={}
        for i,name in enumerate(names.split()):
            cycles,calls,a,b=struct.unpack_from('<QIII',data,base+i*24)
            r=dict(calls=calls,total_ms=ms(cycles))
            if wait:r.update(progress=a,quiet=b,max_ms=ms(struct.unpack_from('<I',data,base+i*24+20)[0]))
            else:r.update(bytes=a,max_ms=ms(b))
            out[name]=r
        return out
    bins=[]
    for i in range(12):
        v=struct.unpack_from('<23I',data,464+92*i)
        if not any(v):continue
        bins.append(dict(start_s=i*5,frames=v[0],receive_ms=10*v[1],plan_ms=10*v[2],
            seal_ms=10*v[3],max_gap_ms=10*v[4],ingress_bytes=v[5],e8_bytes=v[6],
            e9_bytes=v[7],e0_bytes=v[8],e1_bytes=v[9],plans=v[11],tile_bytes=v[12],
            hits=v[13],bg=v[16],obj=v[17],map_dirty=v[18]))
    if sum(b['frames'] for b in bins)!=frames:raise ValueError('frame totals')
    return dict(frames=frames,last_ack_ms=last*10,generation=gen,failed=failures,
        partial=bool(partial),phases=counters(32,'receive plan seal'),
        transfers=counters(104,'D0 D1 D2 D3 E0 E1 E8 E9 EA op70 op73 other'),
        waits=counters(392,'credit drain final_ack',True),bins=bins,
        scope='Last RUN only. Frame start bins, last bin includes all starts after 55s. Counters can include an incomplete frame and menu time.')
if __name__=='__main__':
    print(json.dumps(decode(Path(sys.argv[1]).read_bytes()),indent=2))
