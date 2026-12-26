# SPDX-License-Identifier: MIT
"""Read KURO7's last, uninterrupted debug run. No extrapolation to unobserved seconds."""
import argparse,hashlib,json,re,struct,statistics,math
from pathlib import Path
from decode_cart1155 import decode,ack_cycles

def summary(d):
    g=d.get('ack_gaps_ms',[])
    if not g:return None
    a=sorted(g[1:])
    return dict(first_ms=g[0],intervals=len(a),truncated=d['truncated'],
        median_ms=statistics.median(a) if a else None,p95_ms=a[math.ceil(.95*len(a))-1] if a else None,
        max_ms=max(a,default=None),over70=sum(v>70 for v in a))

def report(directory,edition,suffix):
    raw={}
    for tag in ('game-last','progress','frame','stop'):
        ext='bin' if tag in ('frame','stop') else 'txt'
        raw[tag]=(directory/f'nes-{tag}-debug{edition}{suffix}.{ext}').read_bytes()
    last=dict(item.split('=',1) for item in raw['game-last'].decode().split())
    assert last['id']=='a0' and last['crc']=='23602799'
    assert last['start']==last['stop']==last['base']==last['rt']=='1'
    # In 1404 the first CPU ROM counter is sampled before the cold
    # rendezvous. Keep the failed diagnostic, and only analyze a complete
    # timed display ledger with independent, matching STOP evidence.
    held_first=edition==1404 and last['err']=='2'
    assert last['rom']=='0' and (last['err']=='0' or held_first)
    if edition<1371:assert last['video']=='0'
    if edition==1365:assert last['rx']=='0'
    assert last['menu']=='PREPARED_RESET_HELD'
    times={}
    for seq,stage,elapsed in re.findall(fr'DEBUG{edition} seq=(\d+) stage=(\w+) .*?elapsed_ms=(\d+)',raw['progress'].decode('ascii')):
        assert int(seq)==len(times)
        times[int(seq)]=(stage,int(elapsed))
    assert sum(stage=='DISPLAY_NEXT' for stage,t in times.values())==1
    t=dict(times.values())
    span=t['DISPLAY_STOPPED']-t['DISPLAY_NEXT']
    assert span>=60000 and t['DISPLAY_STOPPED']<=t['STOP_DONE']<=t['BASE_DONE']<=t['MENU_PREPARED']
    stop=raw['stop']
    assert len(stop)==328 and stop[-4:]==(b'\1\1\0\0' if held_first else b'\1\1\1\0')
    first,at,after=struct.unpack_from('<III',stop)
    assert first<=at<=after
    if held_first:
        assert first==0 and 0<at<after and stop[20:23]==bytes([2,0,0])
        assert stop[40:44]==bytes([1,0,0xe5,2])
        assert re.search(fr'stage=DISPLAY_STOPPED 0/{after} elapsed_ms=',raw['progress'].decode('ascii'))
    frame=raw['frame']
    n,a,b=map(int,(last['frames'],last['w1'],last['w2']))
    assert n>=a+b and len(frame)==7616 and struct.unpack_from('<I',frame,4)[0]==edition
    r=dict(edition=edition,crc=last['crc'],id=last['id'],session_frames=n,
           generation=int(last['gen']),to_display_next_ms=t['DISPLAY_NEXT'],display_span_ms=span,
           stop_to_menu_ms=t['MENU_PREPARED']-t['DISPLAY_STOPPED'],stop=True,base=True,menu=last['menu'],
           raw_sha256={k:hashlib.sha256(v).hexdigest() for k,v in raw.items()})
    r['windows']={}
    if held_first:
        r['observer']=dict(first=first,last=at,stopped=after,first_error=2,stop_error=0,
                           firmware_passed=False,reason='first_sample_zero_under_boot_hold')
    for start,end,count in ((1,30,a),(30,60,b),(1,60,a+b)):
        r['windows'][f'{start}-{end}']=dict(frames=count,fps=round(count/(end-start),5),
            ms_per_display=round(1000*(end-start)/count,4) if count else None)
    if edition==1365:
        assert frame[:4]==b'DM61' and not any(frame[8:])
        r.update(first60_fps=None,detail=None,unassigned_frames=n-a-b,
                 note='Only 1-60s is isolated. First second and tail share an unknown split. No KURO7 frame rows.')
    else:
        assert edition in (1368,1369,1370,1371,1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and 60000<=span<65000
        d=decode(frame,board=0xa0)
        assert d['frames']==n and d['generation']==r['generation'] and d['runtime']['result']==1
        rt=d['runtime']
        assert d['failed']==0 and int(last['video'])==rt['video_error']
        if edition in (1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412):
            # A cancelled capture advances the NES generation but never
            # the displayed serial. Check both against their own ledger.
            previous=0
            for peak in sorted(d['peaks'],key=lambda p:p['frame']):
                offset=peak['generation']-peak['frame']
                assert previous<=offset<=r['generation']-n
                previous=offset
            assert n<=r['generation']
            assert d['transfers']['EA']['calls']==d['phases']['seal']['calls']==n
        pending=(rt['sent']-rt['retired'])&65535
        tail=(rt['receiver_error'],rt['video_error'],rt['window_error'],rt['sink_error'])
        # The 60 s guard timestamps the interrupted operation. The last
        # completed display may precede it by a full display interval.
        if edition in (1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412):
            intervals=ack_cycles(frame,n,edition)
            assert len(intervals)==n and not d['truncated'] and min(intervals)>0
            assert abs(sum(intervals)/84000-d['last_ack_ms'])<11
            assert sum(intervals)<=60000*84000
            if held_first:
                assert d['partial'] and sum(intervals)>=59950*84000
                assert [p['frame'] for p in d['peaks'] if p.get('startup')]==[1]
        # 1373 can reach the deadline guard before D2 or just after the
        # following BEGIN. Require a complete display ledger in both cases.
        begin=rt['plan_error']==2 and (
            (edition in (1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(0,7,0,5)) or
            (edition in (1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(0,0,0,0)))
        # A planner deadline after BEGIN can propagate video status 7
        # before a sink error. Require the same next-BEGIN ledger below,
        # including zero pending credit and exactly one three-byte record.
        if edition in (1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(0,7,0,0) and rt['plan_error']==2:
            assert not rt['map_next'] and d['failed']==0
            begin=True
        waiting_begin=edition in (1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(0,7,2,0)
        before_d2=edition in (1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(24,0,0,0)
        # The post-transfer guard runs after counting D2, including a
        # prefetched block while the previous SEAL still awaits credit.
        seal_d2=edition in (1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(24,0,2,2) and pending==1
        # A successful prefetched D1 can hit the deadline guard on return.
        # It cannot be counted as a POP, or the pending SEAL as a display.
        seal_d1=edition in (1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(23,0,2,2) and pending==1
        # The D1 post-transfer deadline can also fire after the previous
        # display was fully retired. Require a balanced output ledger.
        next_d1=edition in (1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(23,0,0,0) and pending==0
        # A deadline guard can interrupt the D0 confirmation after D2.
        # Never infer a completed POP from the two transfer counters.
        confirm_d2=edition in (1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(27,0,0,0) and pending==0
        # 1389 can reach the deadline between input COMMIT and the next
        # BEGIN, or while polling E8 after its first batch. Neither tail
        # is a display. Require the exact prior/next receipt and counters.
        before_begin=(edition in (1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(0,0,2,2) and not pending
                      and not rt['ending'] and rt['plan_error']==0)
        batch_poll=(edition in (1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(0,0,0,5) and rt['plan_error']==3
                    and rt['ending'] and rt['batches']==1)
        # Additional 1404 deadline tails. A D3 wire count is not proof of
        # a valid input COMMIT. A sent E1 is not a final displayed frame.
        end1404=edition in (1404,1405,1406,1407,1411,1412) and ((before_d2 and d['transfers']['D3']['calls']==n+1)
                or (tail==(21,0,2,5) and rt['plan_error']==5)
                or (tail==(0,0,3,2) and not rt['ending']))
        assert rt['plan_error']==0 or begin or batch_poll or end1404
        # The D0 following a D3 can be interrupted by the 60 s guard.
        # Verify all previous display receipts without assuming the next
        # input actually committed. A status failure without a deadline
        # and the exact transfer ledger below remains an error.
        confirm_d3=edition in (1407,1411,1412) and tail==(28,0,0,0) and pending==0
        if confirm_d3:
            tx=d['transfers']
            assert d['partial'] and rt['result']==1 and 59970<=d['last_ack_ms']<=60000
            assert n==r['generation'] and rt['ack_status']==1
            assert tx['E1']['calls']==rt['sent']==rt['retired']
            assert tx['D1']['calls']==tx['D2']['calls']>n and tx['D3']['calls']==n+1
            assert tx['EA']['calls']==d['phases']['seal']['calls']==d['phases']['plan']['calls']==n
            assert not any(rt[k] for k in ('plan_generation','records','plan_bytes','ending','batches','plan_error'))
            assert struct.unpack('<BBHIH',bytes.fromhex(rt['last']))==(3,0,10,n,n)
            r['deadline_tail']=dict(pending=pending,codes=list(tail),last=rt['last'],stage='d3_confirmation')
        elif end1404:
            tx=d['transfers']
            bulk=tail==(21,0,2,5)
            wire=tail==(0,0,3,2)
            assert d['partial'] and 59970*84000<=sum(intervals)<60000*84000
            assert n==r['generation'] and 59970<=d['last_ack_ms']<=60000
            assert tx['D1']['calls']==tx['D2']['calls']>n and tx['D3']['calls']==n+1
            assert tx['E1']['calls']==rt['sent']+int(wire)
            assert pending==int(bulk) and rt['ack_status']==int(not bulk)
            assert d['phases']['plan']['calls']==n+int(bulk)
            assert not rt['records'] and not rt['plan_bytes']
            assert rt['ending']==bulk and rt['batches']==int(bulk)
            assert rt['plan_generation']==(n+1 if bulk else 0)
            assert rt['plan_error']==(5 if bulk else 0)
            assert bool(rt['map_next'])==before_d2
            assert struct.unpack('<BBHIH',bytes.fromhex(rt['last']))==(
                (2,3,2,n+1,n+1) if bulk else (3,0,10,n,n))
            stage='next_section_pending' if bulk else 'next_e1_after_wire' if wire else 'd2_and_d3_counted'
            r['deadline_tail']=dict(pending=pending,codes=list(tail),last=rt['last'],
                                    uncounted_e1=int(wire),plan_error=rt['plan_error'],stage=stage)
        elif before_begin or batch_poll:
            assert d['partial'] and 59970<=d['last_ack_ms']<=60000
            tx=d['transfers']
            assert tx['D1']['calls']==tx['D2']['calls'] and tx['D3']['calls']==n+1
            assert tx['E1']['calls']==rt['sent']==rt['retired']
            assert tx['EA']['calls']==d['phases']['seal']['calls']==n
            assert d['phases']['plan']['calls']==n+int(batch_poll)
            assert not any(rt[k] for k in ('plan_bytes','records','map_next'))
            assert rt['batches']==int(batch_poll) and rt['ack_status']==int(before_begin)
            assert rt['plan_generation']==(r['generation']+1 if batch_poll else 0)
            assert struct.unpack('<B3xIH',bytes.fromhex(rt['last']))==(
                1 if batch_poll else 3,n+int(batch_poll),r['generation']+int(batch_poll))
            r['deadline_tail']=dict(pending=pending,codes=list(tail),last=rt['last'],
                plan_error=rt['plan_error'],stage='next_batch_poll' if batch_poll else 'before_next_begin')
        elif begin or before_d2:
            assert d['partial'] and 59970<=d['last_ack_ms']<=60000 and pending==0
            tx=d['transfers']
            assert tx['E1']['calls']==rt['sent']==rt['retired']
            assert tx['EA']['calls']==d['phases']['seal']['calls']==d['phases']['plan']['calls']==n
            # transfer() counts the wire operation before the trailing
            # deadline guard. Both exits of fn(D2) set receiver code 24.
            counted_d2=(edition in (1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and before_d2 and tx['D1']['calls']==tx['D2']['calls'])
            if counted_d2:
                # The timeout is on the following input, not the preceding
                # display. Allow one receive tail only with a complete ACK
                # timeline and an unfinished map, before any further COMMIT.
                if edition in (1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and d['last_ack_ms']<59990:
                    assert sum(intervals)>=59970*84000 and rt['map_next']>0
                    assert tx['D2']['calls']>n and tx['D3']['calls']==n
                    assert not rt['plan_error'] and r['generation']==n
                else:
                    assert d['last_ack_ms']>=(59970 if edition==1387 else 59990) and tx['D2']['calls']>0
            assert tx['D1']['calls']==tx['D2']['calls']+int(before_d2 and not counted_d2)
            assert tx['D3']['calls']==n+int(begin)
            op,serial,gen=struct.unpack('<B3xIH',bytes.fromhex(rt['last']))
            assert (op,serial,gen)==(1 if begin else 3,n+int(begin),r['generation']+int(begin))
            assert rt['ack_status']==int(before_d2) and rt['plan_generation']==(gen if begin else 0)
            assert rt['records']==int(begin) and rt['plan_bytes']==3*int(begin)
            assert not rt['ending'] and not rt['batches']
            r['deadline_tail']=dict(pending=pending,codes=list(tail),last=rt['last'],
                plan_error=rt['plan_error'],stage='next_begin' if begin else 'd2_counted' if counted_d2 else 'before_d2')
        elif waiting_begin:
            # A guard stopped the next BEGIN before credit came back.
            # Do not attribute this unretired packet to a completed display.
            tx=d['transfers']
            assert pending==1 and d['partial'] and 59970<=d['last_ack_ms']<=60000
            assert tx['E1']['calls']==rt['sent']==rt['retired']+1
            assert tx['EA']['calls']==d['phases']['seal']['calls']==d['phases']['plan']['calls']==n
            assert tx['D1']['calls']==tx['D2']['calls'] and tx['D3']['calls']==n+1
            assert struct.unpack('<B3xIH',bytes.fromhex(rt['last']))==(1,n+1,r['generation']+1)
            assert rt['ack_status']==1 and not any(rt[k] for k in
                ('plan_generation','records','plan_bytes','ending','batches','map_next'))
            r['deadline_tail']=dict(pending=pending,codes=list(tail),last=rt['last'],stage='next_begin_pending')
        elif confirm_d2 or next_d1 or seal_d1 or (edition in (1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and (tail in ((0,0,0,2),(21,0,0,0)) or (tail==(21,0,2,2) and pending==1))):
            # A SEAL receipt can be valid before through() calls the last
            # deadline guard. No increment or EA in that case. Distinguish
            # this from a pending SEAL and a D0 after the preceding EA.
            tx=d['transfers']
            extra=int(tail[3]==2)
            assert d['partial'] and 59950<=d['last_ack_ms']<=60000
            assert (edition in (1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) or r['generation']==n) and rt['ending']==bool(extra)
            assert pending==int(tail[2]==2) and rt['ack_status']==1-pending
            assert tx['D1']['calls']==tx['D2']['calls']+int(seal_d1 or next_d1)
            assert tx['E1']['calls']==rt['sent']==rt['retired']+pending
            assert tx['D3']['calls']==d['phases']['plan']['calls']==n+extra
            assert tx['EA']['calls']==d['phases']['seal']['calls']==n
            assert struct.unpack('<B3xIH',bytes.fromhex(rt['last']))==(3,n+extra,r['generation']+extra)
            assert rt['plan_generation']==(r['generation']+1 if extra else 0)
            assert not rt['records'] and not rt['plan_bytes']
            stage='seal_pending' if pending else 'after_receipt_before_count' if extra else 'next_d0'
            if confirm_d2:
                assert d['last_ack_ms']>=59970 and tx['D2']['calls']>n and not rt['batches']
                stage='d2_confirmation'
            if seal_d1 or next_d1:
                assert d['last_ack_ms']>=59970 and tx['D2']['calls']>=n
                if next_d1:assert not rt['batches']
                stage='next_d1' if next_d1 else 'seal_pending_after_prefetch_d1'
            r['deadline_tail']=dict(pending=pending,codes=list(tail),last=rt['last'],stage=stage)
        elif pending or any(tail[1:]):
            # First fault is DEADLINE (result 1). guard() can interrupt the
            # last transfer or wait callback before retirement. Keep the codes.
            assert edition in (1371,1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and d['partial'] and 59000<=d['last_ack_ms']<=60000
            tx=d['transfers']
            assert tx['EA']['calls']==n
            # transfer() records the E1 on the wire before its trailing
            # deadline guard. send() advances sent/last only after guard
            # succeeds. Require a complete next input and identify the
            # preceding packet. Do not count the interrupted E1 as shown.
            interrupted_e1=(edition in (1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(0,0,3,2) and
                            tx['E1']['calls']==rt['sent']+1)
            if interrupted_e1:
                assert d['last_ack_ms']>=59950 and rt['ending'] and not rt['ack_status']
                assert pending==1 and rt['batches']==1 and not rt['plan_error']
                assert not any(rt[k] for k in ('records','plan_bytes','map_next'))
                assert tx['D1']['calls']==tx['D2']['calls']>n
                assert tx['D3']['calls']==d['phases']['plan']['calls']==n+1
                assert d['phases']['seal']['calls']==n
                assert rt['plan_generation']==r['generation']+1
                op,section,seq,serial,gen=struct.unpack('<BBHIH',bytes.fromhex(rt['last']))
                assert (serial,gen)==(n+1,rt['plan_generation'])
                # The tile batch can already have retired. The next
                # recorded header is then a literal CGRAM chunk (seq 2).
                assert (op,section,seq)==(7,0,1) or (
                    edition==1412 and (op,section,seq)==(2,3,2))
            elif seal_d2 or (edition in (1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and (tail,pending) in (((21,0,2,2),2),((0,0,3,2),1))):
                # Deadline with the next SEAL sent, but no final display ACK.
                # Only count the last complete EA. Preserve outstanding credits.
                assert d['last_ack_ms']>=59950 and rt['ending'] and not rt['ack_status']
                assert tx['D1']['calls']==tx['D2']['calls']
                assert tx['D3']['calls']==d['phases']['plan']['calls']==n+1
                assert tx['E1']['calls']==rt['sent'] and d['phases']['seal']['calls']==n
                assert struct.unpack('<B3xIH',bytes.fromhex(rt['last']))==(3,n+1,r['generation']+1)
                assert rt['plan_generation']==r['generation']+1
            elif edition in (1372,1373,1374,1375,1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(0,0,2,2):
                # Deadline guard rejected a wait before a new output completed.
                # Distinguish the next input COMMIT from the last displayed frame.
                # Apply the same 50 ms bound as the pending SEAL path above
                # only for a checked next-generation SEAL awaiting credit.
                # 1392 can hit the deadline 40 ms after the last display
                # with the next SEAL still in flight. Verify its identity
                # below and never add the pending generation to the FPS.
                seal_wait=edition in (1387,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and rt['last'].startswith('03') and rt['ending']
                assert d['last_ack_ms']>=(59950 if seal_wait else 59970) and pending in (0,1)
                assert tx['D1']['calls']==tx['D2']['calls'] and tx['D3']['calls']==n+1
                assert tx['E1']['calls']==rt['sent'] and d['phases']['seal']['calls']==n
                assert d['phases']['plan']['calls']==n+pending
                if edition in (1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and rt['last'].startswith('03'):
                    assert rt['ending']
                    assert pending==1 and rt['ack_status']==0 and rt['batches']==1
                    assert not rt['records'] and not rt['plan_bytes']
                    assert rt['plan_generation']==r['generation']+1
                    assert struct.unpack('<B3xIH',bytes.fromhex(rt['last']))==(3,n+1,rt['plan_generation'])
            else:
                assert pending==1 and tail in ((0,7,3,0),(21,0,2,2))
            r['deadline_tail']=dict(pending=pending,codes=list(tail),last=rt['last'])
            if interrupted_e1:
                r['deadline_tail'].update(stage='e1_after_wire_before_sent',uncounted_e1=1)
            if edition in (1385,1386,1387,1388,1389,1390,1391,1392,1393,1394,1395,1396,1397,1398,1399,1400,1401,1402,1403,1404,1405,1406,1407,1411,1412) and tail==(0,0,2,2) and rt['ending']:
                r['deadline_tail']['stage']='seal_pending'
        rx=int(last['rx'])
        assert rx==rt['receiver_error'] and (rx==0 or before_d2 or seal_d2 or seal_d1 or next_d1 or confirm_d2 or confirm_d3 or (rx==21 and d['partial'] and 59000<=d['last_ack_ms']<=60000))
        # Runtime suffix relative to frames at +1400. Check linked deadline.
        assert struct.unpack_from('<I',frame,1568+1392)[0]==6000
        r.update(first60_fps=round(n/60,5),cadence=summary(d),detail=d)
    return r

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('--edition',type=int,default=1368,choices=[1365,*range(1368,1408),1411,1412])
    p.add_argument('--suffix',default='')
    opt=p.parse_args()
    print(json.dumps(report(opt.directory,opt.edition,opt.suffix),indent=2))
