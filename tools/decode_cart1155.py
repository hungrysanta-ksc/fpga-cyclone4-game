"""Decode m5z, M4B and NROM last-RUN data. Operation times overlap phases, never add the two."""
import json,struct,sys
from pathlib import Path
def decode(data):
    magic,edition,frames,last,clock,failures,partial,gen=struct.unpack_from('<8I',data)
    # 1365 retains the 1310 RUN snapshot, 168 switch records and 12 x 32 B peaks.
    if edition==1365:
        edition=1310
    if len(data)!=7616 or magic!=0x3531425a or edition not in (1155,1156,1157,1158,1159,1300,1301,1302,1303,1304,1305,1306,1307,1308,1309,1310):
        raise ValueError('invalid or unsupported RUN data')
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
            hits=v[13],bg=v[16],obj=v[17],map_dirty=v[18],d0_calls=v[20]//8))
    if sum(b['frames'] for b in bins)!=frames:raise ValueError('frame totals')
    extra={}
    if edition in (1301,1302,1303,1304,1305,1306,1307,1308,1309,1310):
        # ARM EABI layout of the 1301-1310 post-run snapshot. Do not report
        # pointers, cached payloads or other fields not needed for triage.
        r=memoryview(data)[1568:2988]
        if struct.unpack_from('<I',r,1400)[0]!=frames or struct.unpack_from('<H',r,1412)[0]!=gen:
            raise ValueError('runtime snapshot identity')
        sent,retired=struct.unpack_from('<HH',r,48)
        batches,pending,plan_gen=struct.unpack_from('<HHH',r,1088)
        extra['runtime']=dict(result=r[1414],receiver_error=r[1415],video_error=r[1416],
            sent=sent,retired=retired,last=r[52:62].hex(),window_error=r[62],ack_status=r[66],
            sink_error=r[99],map_next=r[101],plan_error=r[1095],plan_generation=plan_gen,
            batches=batches,plan_bytes=pending,records=r[1094],ending=bool(r[1100]))
    if edition>=1306:
        count=struct.unpack_from('<I',data,464+92*3)[0]
        limit=168 if edition==1310 else 180 if edition==1309 else 192
        extra['switch']=switch1306(data,min(limit,count),ms)
        extra['switch_truncated']=count>limit
        if edition in (1309,1310) and clock:
            extra['peaks']=peaks1309(data,ms,edition)
    return dict(frames=frames,last_ack_ms=last*10,generation=gen,failed=failures,
        partial=bool(partial),phases=counters(32,'receive plan seal'),
        transfers=counters(104,'D0 D1 D2 D3 E0 E1 E8 E9 EA op70 op73 other'),
        waits=counters(392,'credit drain final_ack',True),bins=bins,
        scope='Last RUN only. Frame start bins, last bin includes all starts after 55s. Counters can include an incomplete frame and menu time.',**extra)
def peaks1309(data,ms,edition=1309):
    result=[]
    for i in range(12):
        offset=7040+i*32 if edition==1310 else 7328+i*20
        gap,frame,gen,a,b,c=struct.unpack_from('<IHHIII',data,offset)
        if not gap:continue
        if a+b+c!=gap or not frame:raise ValueError('peak identity or timing')
        result.append(dict(start_s=i*5,frame=frame,generation=gen,first=frame==1,
                           gap_ms=ms(gap),to_commit_ms=ms(a),commit_to_seal_ms=ms(b),
                           seal_to_ack_ms=ms(c)))
        if edition==1310:
            first,end,receipt=struct.unpack_from('<iiI',data,offset+20)
            if receipt>c or end>a or first>end:raise ValueError('peak phase order')
            result[-1].update(first_d1_relative_ms=ms(first),end_d2_relative_ms=ms(end),
                              data_ms=ms(end-first),end_d2_to_commit_ms=ms(a-end),
                              seal_entry_to_wire_done_ms=ms(c-receipt),wire_done_to_ack_ms=ms(receipt))
    return result

def switch1306(data,count,ms):
    # The first event has no preceding ACK in this window. Delta work
    # includes any prefetch issued after the preceding display receipt.
    result=[]
    prev=None
    for i in range(count):
        record=struct.unpack_from('<HHIIIHHHH',data,3008+24*i)
        frame,gen,ack,commit,seal,*ops=record
        def delta(a,b):return ms((a-b)&0xffffffff)
        item=dict(frame=frame,generation=gen,commit_to_seal_ms=delta(seal,commit),
                  seal_to_ack_ms=delta(ack,seal))
        if prev is not None:
            if frame!=prev[0]+1:raise ValueError('switch frame sequence')
            item.update(gap_ms=delta(ack,prev[2]),ack_to_commit_ms=delta(commit,prev[2]))
            for key,a,b in zip(('d0_calls','e8_calls','e1_bytes','tile_bytes'),ops,prev[5:]):
                item[key]=(a-b)&65535
        result.append(item)
        prev=record
    return result

if __name__=='__main__':
    print(json.dumps(decode(Path(sys.argv[1]).read_bytes()),indent=2))
