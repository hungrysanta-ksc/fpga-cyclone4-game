# SPDX-License-Identifier: MIT
"""V47 debug only. Attribute 5s frame-start maxima to input generations.
Usage: import apply(src) after copying the debug tree. To decode:
python tools/diag_fps1474.py <nes-frame-debug1474.bin> [more V47 traces].
"""
import json
from pathlib import Path
import struct
import sys

from prepare_boards1311 import edit


def apply(src):
    edit(Path(src)/'nes_native_runtime165.c',
         ('  if(!nes_native165_prepare(r,true,transfer,s))return fail(s,NES_RUNTIME165_RECEIVE);',
          '''  if(!nes_native165_prepare(r,true,transfer,s))return fail(s,NES_RUNTIME165_RECEIVE);
  /* Only a checked negative D3 enters WAIT_ABORT. Unlike a D0 poll or
   * a missing generation, this is a deliberate ARM rejection. */
  if(nes_board_id==0xa2 && !movement_slot && r->state==NES_NATIVE807_WAIT_ABORT){
   ptrcache[1861]++;
   ptrcache[1862]+=65536u;
  }'''),
         ('  bool timed_ms=!movement_slot && (nes_board_id==0x85 || nes_board_id==0x8f);',
          '''  bool capture1474=nes_board_id==0xa2;
  bool timed_ms=!movement_slot && (capture1474 || nes_board_id==0x85 || nes_board_id==0x8f);'''),
         ('    peak[7]=now-ptrcache[1859];',
          '''    /* 1859 may belong to an older SEAL. V47 records the previous
     * displayed generation and negative D3 count in this interval. */
    peak[7]=capture1474?ptrcache[1862]:now-ptrcache[1859];'''),
         ('    window[2]=stamps|__builtin_popcountll(s->resident->map_upload);\n   }',
          '''    window[2]=stamps|__builtin_popcountll(s->resident->map_upload);
   }
   /* Advance the baseline on every ACK, including non-maxima. */
   if(capture1474)ptrcache[1862]=s->generation;'''))


def decode(data, board=0xa2):
    """Read V47 maxima at full DWT resolution. Do not infer per-cause
    FPGA rejection counts from missing generations or D0 traffic.
    First D1 is the start of the first read in the successfully committed
    generation. It can precede the preceding ACK. Last D2 is the end of
    the transfer, before its confirmation, not the start of COMMIT.
    """
    if board!=0xa2 or len(data)!=7616:
        raise ValueError('expected V47 RUN')
    magic,edition,frames,last,clock,failed,partial,generation=struct.unpack_from('<8I',data)
    if magic!=0x3531425a or edition!=1474 or not clock:
        raise ValueError('expected timed 1474 RUN')
    def ms(t):return round(t/84000,5)
    peaks=[]
    counts=[struct.unpack_from('<I',data,464+92*i)[0] for i in range(12)]
    over500,rejected,tail=struct.unpack_from('<III',data,1860*4)
    d3=struct.unpack_from('<I',data,104+24*3+8)[0]
    if sum(counts)!=frames or rejected+frames>d3 or (tail&65535)!=generation:
        raise ValueError('D3, frame or generation total')
    ack=struct.unpack_from('<%dH'%min(frames,2016),data,3008)
    for i,count in enumerate(counts):
        gap,frame,gen,a,b,c,first,end,prev,skips=struct.unpack_from('<IHHIIIiiHH',data,7040+32*i)
        if not count:
            if gap:raise ValueError('peak without ACK')
            continue
        if not sum(counts[:i])<frame<=sum(counts[:i+1]) or not gap or a+b+c!=gap:
            raise ValueError('peak frame, bin or phase')
        if frame<=len(ack) and ((ack[frame-1]-(gap>>11))&65535)>1:
            raise ValueError('peak disagrees with ACK')
        if first>end or end>a:
            raise ValueError('first D1 or last D2')
        mark,receipt,stamp=struct.unpack_from('<III',data,4*(1866+i*3))
        rows=stamp&255
        if rows>64 or max(mark,receipt)>b+c:
            raise ValueError('map or tile mark')
        # Shifted left once by the logger, the low byte is now map rows.
        # Only an IDLE BEGIN followed by three D2 transfers fills all fields.
        ticks=[(stamp>>n)&255 for n in (24,16,8)]
        if any(t>127 for t in ticks):raise ValueError('D2 high bits')
        delta=(gen-prev)&65535
        if not delta or skips>=delta or (frame==1 and prev):
            raise ValueError('generation order')
        peaks.append(dict(start_s=i*5,frame=frame,generation=gen,previous_generation=prev,
            missing=delta-1,d3_rejected=skips,unaccounted=delta-1-skips,
            gap_ms=ms(gap),first_d1_relative_ms=ms(first),end_d2_relative_ms=ms(end),
            to_commit_ms=ms(a),commit_to_seal_ms=ms(b),seal_to_ack_ms=ms(c),
            e9_mark_ms=ms(mark) if mark else None,last_receipt_ms=ms(receipt) if receipt else None,
            map_rows=rows,d2_ticks=ticks if any(ticks) else None))
    if sum(p['d3_rejected'] for p in peaks)+(tail>>16)>rejected:
        raise ValueError('D3 rejection accounting')
    return dict(edition=edition,frames=frames,last_ack_ms=last*10,failed=failed,partial=bool(partial),
        generation=generation,d3=d3,d3_rejected=rejected,rejected_since_last_ack=tail>>16,
        over500=over500,peaks=peaks)


def test():
    # Two ACKs per bin. The preceding ACK is not necessarily a peak.
    # First D1 can be prefetched. The last bin exceeds the 16-bit ring
    # range, but its full-resolution peak must remain usable.
    data=bytearray(7616)
    struct.pack_into('<8I',data,0,0x3531425a,1474,24,5999,1,0,1,60)
    struct.pack_into('<I',data,104+24*3+8,37)
    struct.pack_into('<III',data,1860*4,1,13,60|1<<16)
    for i in range(12):
        end=2*i+2
        gap=84000*(1700 if i==11 else 50)
        struct.pack_into('<I',data,464+i*92,2)
        struct.pack_into('<HH',data,3008+i*4,1300,(gap>>11)&65535)
        struct.pack_into('<IHHIIIiiHH',data,7040+32*i,gap,end,5*i+5,
                         gap-2000000,1000000,1000000,-84000,0,5*i+2,1)
        struct.pack_into('<III',data,4*(1866+i*3),0,84000,0x01020304)
    report=decode(data)
    assert report['d3_rejected']==13 and report['rejected_since_last_ack']==1
    assert len(report['peaks'])==12 and report['peaks'][11]['gap_ms']==1700
    for peak in report['peaks']:
        assert peak['first_d1_relative_ms']==-1 and peak['d2_ticks']==[1,2,3]
        assert peak['map_rows']==4 and peak['d3_rejected']==peak['unaccounted']==1
    for offset in (4,464,7040,7044,7048,7070,4*1862,3008+2):
        bad=data.copy()
        bad[offset]^=8
        try:decode(bad)
        except ValueError:pass
        else:raise AssertionError(offset)
    print('PASS 12 V47 maxima, negative first D1, long gap, D3 rejection, 8 corruptions')


if __name__=='__main__':
    for name in sys.argv[1:]:
        if name=='--test':test()
        else:print(json.dumps(decode(Path(name).read_bytes()),indent=2))
