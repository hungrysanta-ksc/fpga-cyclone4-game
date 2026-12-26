# SPDX-License-Identifier: MIT
"""Summarize the three 1368 runs without mixing elapsed windows and start bins."""
from report_fps1368 import report,Path,json,struct
from itertools import accumulate
import sys

def analyze(folder):
    rows=[]
    for suffix in ('',' (1)',' (2)'):
        run=report(folder,1368,suffix)
        d=run.pop('detail')
        assert not d['truncated'] and d['runtime']['receiver_error']==21
        # Final ACK cycles since RUN, before rounding each interval to ms.
        data=(folder/f'nes-frame-debug1368{suffix}.bin').read_bytes()
        times=list(accumulate(struct.unpack_from(f"<{d['frames']}I",data,3008)))
        assert abs(times[-1]/84000-d['last_ack_ms'])<11
        peak=max(d['peaks'],key=lambda x:x['gap_ms'])
        assert peak['gap_ms']==run['cadence']['max_ms']
        assert d['transfers']['E8']['bytes']==d['transfers']['E8']['calls']*20
        run.update(long_gaps=[dict(frame=i+1,end_s=round(times[i]/84e6,5),gap_ms=v)
                              for i,v in enumerate(d['ack_gaps_ms']) if v>=500],
            suffix=suffix,last_ack_ms=d['last_ack_ms'],runtime=d['runtime'],
            failed=d['failed'],partial=d['partial'],peak=peak,
            peak_end_s=round(times[peak['frame']-1]/84e6,5),
            ack_per_5s=[sum(i*84000000<=t<(i+5)*84000000 for t in times) for i in range(0,60,5)],
            phases=d['phases'],transfers=d['transfers'],bins=d['bins'])
        assert sum(run['ack_per_5s'])==run['session_frames']
        rows.append(run)
        print(suffix,run['first60_fps'],run['peak_end_s'],run['ack_per_5s'],run['cadence']['over70'])
    return dict(edition=1368,crc='23602799',fps=round(sum(r['session_frames'] for r in rows)/180,5),
                scope='60s per run. ACK bins use cumulative DWT cycles. Firmware bins use frame starts. SPI transfers overlap phases.',
                runs=rows)

if __name__=='__main__':
    data=analyze(Path(sys.argv[1]))
    (Path(__file__).resolve().parents[1]/'analysis/nes-hardware1368.json').write_bytes((json.dumps(data,indent=2)+'\n').encode())
