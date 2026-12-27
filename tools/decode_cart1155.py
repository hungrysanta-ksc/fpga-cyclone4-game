"""Decode m5z, M4B and NROM last-RUN data. Operation times overlap phases, never add the two."""
import json,struct,sys
from pathlib import Path
def layout(edition):
    # AXD timing and the 1413 mapper extension kept the 1412 wire format.
    return 1412 if edition in (1413,1414,1415,1416,1417,1418,1419,1420,1421,1422,1423,1424,1425,1426,1427,1428,1429,1430) else edition

def ack_cycles(data,frames,edition):
    edition=layout(edition)
    if edition in (1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
        # Endpoint difference modulo 2^16 in units of 2048 cycles.
        return tuple(v<<11 for v in struct.unpack_from(f'<{min(frames,2016)}H',data,3008))
    return struct.unpack_from(f'<{min(frames,1008)}I',data,3008)

def decode(data, *, board=None):
    magic,edition,frames,last,clock,failures,partial,gen=struct.unpack_from('<8I',data)
    grouped=edition in (1429,1430)
    tile_trace=edition in (1418,1419,1420,1421,1422,1423,1424,1425,1426,1427,1428,1429,1430)
    edition=layout(edition)
    # 1365 retains the 1310 RUN snapshot, 168 switch records and 12 x 32 B peaks.
    if edition==1365:
        edition=1310
    if edition in (1368,1369,1370,1371,1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
        if board is None or board==0x84:
            raise ValueError('1368+ requires the matching board ID. DQ4 uses the movement decoder.')
        if board==0xa7 and edition<1378:
            edition=1310
    if len(data)!=7616 or magic!=0x3531425a or edition not in (1155,1156,1157,1158,1159,1300,1301,1302,1303,1304,1305,1306,1307,1308,1309,1310,1368,1369,1370,1371,1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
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
        if edition in (1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
            # Field 15 was the nested emit timer. Only a validated E0 with
            # SEAL as sole remaining packet (or retired) is a display probe.
            if v[8]%20 or v[15]>v[8]//20:raise ValueError('E0 accounting')
            bins[-1].update(display_e0=v[15],queue_e0=v[8]//20-v[15])
    if sum(b['frames'] for b in bins)!=frames:raise ValueError('frame totals')
    extra={}
    if edition in (1301,1302,1303,1304,1305,1306,1307,1308,1309,1310,1368,1369,1370,1371,1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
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
    if edition in (1368,1369,1370,1371,1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
        if clock:
            # 752..1759 are elapsed cycles, including the initial wait.
            raw=ack_cycles(data,frames,edition)
            if edition in (1370,1371,1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
                extra['over500'],extra['ack47'],extra['ack20']=struct.unpack_from('<III',data,1860*4)
                if grouped:
                    extra['sample_count']=extra.pop('ack47')
                    extra['followers_remaining']=extra.pop('ack20')
                elif tile_trace:
                    extra['late_samples']=extra.pop('ack47')
                    extra['early_samples']=extra.pop('ack20')
                eps=2047 if edition in (1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412) else 0
                if frames<=len(raw) and not (sum(x>=42000000+eps for x in raw[1:])<=extra['over500']<=sum(x>=42000000-eps for x in raw[1:])):
                    raise ValueError('500ms gap count mismatch')
            extra['ack_gaps_ms']=[ms(x) for x in raw]
            extra['truncated']=frames>len(raw)
            if edition in (1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
                extra['quantum_cycles']=2048
                if max(struct.unpack_from('<I',data,7040+32*i)[0] for i in range(12))>=65535*2048:
                    raise ValueError('gap wrap possible, use full-resolution peaks and counters')
            extra['peaks']=peaks1309(data,ms,1310)
            if grouped:
                n=extra['sample_count']
                if n!=len(extra['peaks']) or extra['followers_remaining']!=(-n)%3:
                    raise ValueError('incomplete gap probe')
            for peak in extra['peaks']:
                if tile_trace:
                    slot=peak['start_s']//5
                    first,receipt,rows=struct.unpack_from('<III',data,4*(1866+3*slot))
                    if rows>64 or max(ms(first),ms(receipt))>peak['gap_ms']:
                        raise ValueError('tile probe range')
                    peak.update(slot=slot,start_s=None,window_end_s=None,
                        tile_probe=dict(first_e9_ms=ms(first) if first else None,
                                        last_receipt_ms=ms(receipt) if receipt else None,map_rows=rows))
                elif edition in (1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
                    # D0 samples the producer during the SPI transaction.
                    # The observation bracket is not a ready-edge timestamp.
                    offset=4*(1866+3*(peak['start_s']//5))
                    empty,done,stamp=struct.unpack_from('<III',data,offset)
                    first=peak['first_d1_relative_ms']
                    if empty and empty<done:
                        raise ValueError('D0 observation order')
                    probe=peak['input_probe']=dict(
                        last_empty_start_relative_ms=round(first-ms(empty),4) if empty else None,
                        first_ready_end_relative_ms=round(first-ms(done),4),
                        ready_response_to_d1_ms=ms(done),
                        ready_uncertainty_ms=ms(empty-done) if empty else None)
                    # 1373 MXR supplies a 15-bit host clock / 84 MHz.
                    # Other bitstreams may leave D2 timestamp bits tied low.
                    if board==0xa0 and stamp>>24==1:
                        fields=('capture_to_offer','release_to_capture','offer_to_first_read')
                        ticks={name:(stamp>>(8*j))&255 for j,name in enumerate(fields)}
                        if any(v>127 for v in ticks.values()):raise ValueError('D2 stamp')
                        if edition in (1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
                            v=ticks['offer_to_first_read']
                            probe['discard']=('none','chr_conflict','geometry','export')[v>>5]
                            ticks['offer_to_first_read']=v&31
                            probe['release_event']='previous_plan_closed_and_reader_drained_to_first_start'
                        probe['fpga_ticks']=ticks
                        if 0<ticks['capture_to_offer']<127:
                            probe['fpga_bounds_ms']={name:[ms(max(0,v-1)*32768),ms((v+1)*32768)]
                                if v!=127 else None for name,v in ticks.items()}
                        if edition in (1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412) and ticks['offer_to_first_read']==31:
                            probe.setdefault('fpga_bounds_ms',{})['offer_to_first_read']=[ms(30*32768),None]
                        if edition in (1385,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
                            # Preserve the raw field name for the wire format only.
                            probe['release_event']='previous_plan_closed_and_reader_drained'
                            code=ticks['release_to_capture']
                            dt=code if code<64 else 64-code
                            step=32768/84000
                            bounds=(None if code==127 else [round((dt-1)*step,5),
                                    None if code==63 else round((dt+1)*step,5)])
                            probe.setdefault('fpga_bounds_ms',{})['release_to_capture']=bounds
                    if edition in (1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
                        slot=peak['start_s']//5
                        if slot not in (0,1,2,3,4,5,8,9) and not (edition in (1404,1405,1406,1407,1408,1409,1410,1411,1412) and slot==10 and peak['first']) and not (edition in (1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412) and slot in (6,7)) and not (edition==1412 and slot==11):raise ValueError('unknown peak slot')
                        lo,hi={8:(46.08,46.72),9:(47.36,48.)}.get(slot,(10*slot,10*slot+10))
                        if edition in (1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412):
                            lo,hi={8:(30,35),9:(55.04,56.32),3:(35,40)}.get(slot,(lo,hi))
                        if edition in (1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412) and slot in (6,7):
                            # The next ACK after the running maximum. A later
                            # maximum can displace it right at the bin edge.
                            lo,hi=(slot-5)*10,(slot-4)*10
                            peak['successor_of_slot']=slot-5
                        if edition in (1404,1405,1406,1407,1408,1409,1410,1411,1412) and slot==10:
                            lo,hi=0,10
                            peak['startup']=True
                        if edition==1412 and slot==11:lo,hi=30.5,31.15
                        peak.update(slot=slot,start_s=lo,window_end_s=hi)
                i=peak['frame']-1
                if i>=frames or (i<len(raw) and abs(ms(raw[i])-peak['gap_ms'])>(0.0245 if edition in (1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1408,1409,1410,1411,1412) else 0)):
                    raise ValueError('peak disagrees with ACK history')
    elif edition>=1306:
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
