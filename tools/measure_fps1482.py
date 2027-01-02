# SPDX-License-Identifier: MIT
"""Read the five TMNT 1481 last-RUN traces. ACK timings count presentations, not unique game frames."""
from pathlib import Path
from statistics import median
import json
import re
import struct


import history_fps1474 as hist,diag_fps1480 as diag

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT.parent / 'probes/nes-window1482'


def read(directory, index, chip, crc):
    suffix = f' ({index})' if index else ''

    def file(kind, ext):
        return directory / f'nes-{kind}-debug1481{suffix}.{ext}'

    data = bytearray(file('frame', 'bin').read_bytes())
    header = dict(x.split('=', 1) for x in file('game-last', 'txt').read_text().split())
    progress = file('progress', 'txt').read_text().splitlines()
    stop = file('stop', 'bin').read_bytes()
    assert (header['id'], header['crc']) == (chip, crc)
    assert header['start'] == header['stop'] == '1' and header['err'] == header['long'] == '0'
    assert header['menu'] == 'PREPARED_RESET_HELD' and len(stop) == 328
    events = [re.search(r'^DEBUG1481 seq=\d+ stage=(\w+) (\d+)/(\d+)', l).groups()
              for l in progress if l.strip()]
    stages = [ev[0] for ev in events]
    done = len(stages) - 1 - stages[::-1].index('DISPLAY_STOPPED')
    assert stages[done:done + 3] == ['DISPLAY_STOPPED', 'STOP_START', 'STOP_DONE']
    assert stages[-1] == 'MENU_PREPARED' and events[-1][1:] == ('65536', '65536')
    start, _, end = struct.unpack_from('<III', stop)
    assert (start, end) == tuple(map(int, events[done][1:]))
    assert len(data) == 7616 and struct.unpack_from('<I', data, 4)[0] == 1481
    d=diag.decode(data)
    g=[v*2048/84000 for v in struct.unpack_from('<%dH'%d['frames'],data,3008)]
    assert d['frames']==int(header['frames']) and abs(sum(g)-d['last_ack_ms'])<15 and 59500<d['last_ack_ms']<=60000
    assert not d['failed'] and header['rt']=='1' and int(header['io'].split('/')[0])-int(header['io'].split('/')[1]) in (1,2)
    d.update(fps=round(len(g)/60,3),over60=sum(v>60 for v in g),worst_ms=round(max(g),2),slot=1 if index<4 else 3,
             negative=struct.unpack_from('<I',data,7444)[0],io=header['io'],menu=header['menu'])
    # Only the common five-second bins use the old traffic layout.
    d['bytes_per_ack']={k:round(sum(struct.unpack_from('<I',data,464+92*i+4*j)[0]
                        for i in range(12))/len(g),3) for k,j in [('tile',12),('e8',6)]}
    d['history']=hist.decode(stop)
    d['generation']=int(header['gen'])
    assert d['generation']==struct.unpack_from('<I',data,28)[0]
    d['median_ms']=round(median(g),2)
    windows={}
    for lo,hi in [(0,12),(10,11),(11,12),(10,12)]:
        rows=[struct.unpack_from('<23I',data,464+92*j) for j in range(lo,hi)]
        r=list(map(sum,zip(*rows)))
        windows[f'{lo*5}-{hi*5}']=dict(fps=round(r[0]/(5*(hi-lo)),3),obj32=round(r[14]/r[0],2),
            tile_bytes=round(r[12]/r[0],2),seal_phase_ms=round(10*r[3]/r[0],2))
    d.update(crc=crc,windows=windows,attack=index in (1,3,4))
    return d


def summarize():
    runs=[read(Path.home()/'Downloads',i,*[('98','dbb3bc30'),('7c','a86bdda9'),('a2','1f590c8c')][i//2]) for i in range(5)]
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'physical1481.json').write_text(json.dumps(runs,indent=2))
    return [{k:d[k] for k in ('crc','slot','attack','frames','fps','over60','over500','worst_ms','generation','windows')} for d in runs]


if __name__=='__main__':
    for d in summarize():print(d)
