# SPDX-License-Identifier: MIT
"""Lagrange Point 1446 last RUN and 1447 linked SPI comparison, not a FPS forecast."""
from collections import Counter
import json,re,sys,struct
from pathlib import Path
from zlib import crc32
from hashlib import sha256
from check_fps1414 import probe,SIZES
from decode_cart1155 import decode,ack_cycles
from prepare_lag1447 import BASE,OUT,WORK,DEST
from prepare_cart1446 import MODES,rom
from unittest.mock import patch

FAST=('D0','D1','D2','D3','E0','E1','E8','E9','EA')

def recording():
    dl=Path.home()/'Downloads'
    game=rom('lag').read_bytes()
    ident=crc32(game)
    assert ident==0xa1e48d00
    logs=[p for p in dl.glob('nes-game-last-debug1446*.txt') if 'id=c7 crc=a1e48d00' in p.read_text()]
    log,=logs
    def raw(kind,ext):
        return log.with_name(log.stem.replace('game-last',kind)+'.'+ext).read_bytes()
    assert 'err=0' in log.read_text() and 'rt=1 rx=0 video=0' in log.read_text()
    progress=raw('progress','txt')
    last=re.findall(rb'stage=DISPLAY_STOPPED (\d+)/(\d+)',progress)[-1]
    assert tuple(map(int,last))==struct.unpack_from('<III',raw('stop','bin'))[::2]
    data=bytearray(raw('frame','bin'))
    assert len(data)==7616 and struct.unpack_from('<II',data)==(0x3531425a,1446)
    # The 1446 non-DQ4 capture uses the 1430 grouped layout in decode_cart1155.
    # Alter only the format label in this private, in-memory decoder copy.
    struct.pack_into('<I',data,4,1430)
    d=decode(data,board=0xc7)
    a=d['runtime']
    assert a['sent']==a['retired'] and not d['failed'] and not a['video_error']
    gaps=[v/84000 for v in ack_cycles(data,d['frames'],1430)]
    assert len(gaps)==d['frames']==462 and len(d['peaks'])==12
    assert [p['frame'] for p in d['peaks']]==list(range(305,317))
    ranges={}
    for field in ('first_d1_relative_ms','data_ms','commit_to_seal_ms','seal_to_ack_ms','gap_ms'):
        samples=[p[field] for p in d['peaks']]
        ranges[field]=[min(samples),max(samples)]
    bulk={k:d['transfers'][k]['bytes'] for k in FAST}
    return dict(edition=1446,board='c7',last_run_only=True,
        ack_count=len(gaps),start_to_final_ms=round(sum(gaps),4),
        fps=round(len(gaps)*1000/sum(gaps),3),boot_ms=round(gaps[0],4),
        largest_interval_ms=round(max(gaps[1:]),4),
        intervals_above_60ms=sum(g>60 for g in gaps[1:]),
        nearest_fields=dict(sorted(Counter(round(g/16.64) for g in gaps[1:]).items())),
        samples_305_to_316=ranges,rx=d['phases']['receive'],seal=d['phases']['seal'],
        d0=d['transfers']['D0'],bulk_bytes=bulk,retired=a['retired'])

def observed(path,board):
    return {f'{op:02X}':probe(path/'link/src/obj-nes-100/sd2snes.elf',op,n,board)[-1] for op,n in SIZES.items()}

def clocks(arm):
    result={}
    for mode in MODES:
        hz=observed(arm/mode,0xc7)
        for k,v in hz.items():assert v==(5250000 if k in FAST and arm!=BASE/'trial' else 2625000),(k,v)
        if arm!=BASE/'trial':
            for board in (0xc5,0xc6,0x84):
                ctrl=probe(arm/mode/'link/src/obj-nes-100/sd2snes.elf',0xe1,259,board)[-1]
                assert ctrl==(5250000 if board==0x84 else 2625000)
        result[mode]=hz
    assert result['debug']==result['release']
    return result['debug']

def replay(arm):
    import replay_cart1446 as bench
    with patch.object(bench,'OUT',OUT):
        scene='laga' if arm==BASE/'trial' else 'laga-new'
        rows=[bench.examine(scene,arm,m) for m in MODES]
    assert rows[0]==rows[1]
    return dict(sha=rows[0]['sha'],warm=rows[0]['warm'],scroll=rows[0]['scroll'])

def validate():
    for case in ('steady','dirty'):
        for early in (0,1):
            for phase in (1,2):
                log=(WORK/f'{case}-{early}-{phase}-vsim.log').read_text(errors='ignore')
                assert f'PASS lag1447 early={early} phase={phase}' in log and '# Errors: 0,' in log
    spi=json.loads((OUT/'lag/spi1414/result.json').read_bytes())
    assert spi['board']=='lag' and len(spi['phases'])==16
    for f,digest in spi['sources'].items():
        if f.endswith('_tb.sv'):continue
        assert sha256((DEST/f).read_bytes()).hexdigest()==digest
    for name in ('laga','laga-new'):
        root=OUT/'captures'/name
        for log,marker in [('lag','PASS pin capture'),('replay-1445-lag','PASS replay normal=224 blank=0 raw=0 clip=0 valid=1')]:
            text=(root/(log+'-vsim.log')).read_text(errors='replace')
            assert marker in text and '# Errors: 0,' in text
    pins=[(OUT/'captures'/n/'lag-pins.txt').read_bytes() for n in ('laga','laga-new')]
    assert pins[0] and pins[0]==pins[1]
    return dict(phases=spi['phases'],lease_checks=8,slot_pins_sha256=sha256(pins[0]).hexdigest())

def measure(arm):
    gains=clocks(arm)
    check=replay(arm)
    print('PASS',arm.name,gains,check,flush=True)
    return dict(hz=gains,replay=check)

def main():
    WORK.mkdir(exist_ok=True,parents=True)
    a=recording()
    reference=WORK/'baseline.json'
    if 'base' in sys.argv or not reference.exists():
        reference.write_text(json.dumps(measure(BASE/'trial'),indent=2))
    if 'base' in sys.argv:return
    r={'1446':json.loads(reference.read_bytes()),'1447':measure(OUT/'trial')}
    assert r['1446']['replay']==json.loads(json.dumps(r['1447']['replay']))
    for row in r.values():
        row['same_trace_wire_ms']=round(sum(count*8e3/row['hz'][op] for op,count in a['bulk_bytes'].items()),3)
    report=dict(hardware=a,comparison=r,rtl=validate(),wire_scope='Same recorded traffic, wire time only. No model of new polling counts, skipped windows or actual FPS.')
    (WORK/'comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS LAG 1447',a['fps'],r['1446']['same_trace_wire_ms'],r['1447']['same_trace_wire_ms'])

if __name__=='__main__':main()
