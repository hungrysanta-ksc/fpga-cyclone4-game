# SPDX-License-Identifier: MIT
"""Measure Lagrange Point 1450 final ACKs and the independent Mesen ladder path.

Run 'python tools/metrics_lag1451.py --mesen' with the 1450 logs, Japan ROM
and saved 1a checkpoint. Omit --mesen to reuse the local reference trace.
Only aggregate metadata is written to metrics.json. Route timings are not
synchronized. The two previous builds use the archived 1450 measurements.
"""
from hashlib import sha256
from io import BytesIO
from itertools import accumulate, groupby
from pathlib import Path
from zlib import crc32
import argparse
import json
import re
import struct

from decode_cart1155 import decode, ack_cycles


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT.parent/'probes/nes-window1451/lag'
DL = Path.home()/'Downloads'
RATES = (0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55)
SEED_SHA = 'f08487694f8d3a4b0c903e80188f8cb11ff1fc95451cd1622ea6178100540a21'


def measure(label):
    def raw(kind, ext):
        return (DL/f'nes-{kind}-debug{label}.{ext}').read_bytes()
    words = set(raw('game-last', 'txt').decode().split())
    assert {'id=c7', 'crc=a1e48d00', 'err=0', 'rt=1', 'stop=1',
            'video=0', 'base=1', 'menu=PREPARED_RESET_HELD'} <= words
    progress = raw('progress', 'txt')
    last = re.findall(rb'stage=DISPLAY_STOPPED (\d+)/(\d+)', progress)[-1]
    assert tuple(map(int, last)) == struct.unpack_from('<III', raw('stop', 'bin'))[::2]
    assert b'stage=MENU_PREPARED 65536/65536' in progress
    data = bytearray(raw('frame', 'bin'))
    assert len(data) == 7616 and struct.unpack_from('<II', data) == (0x3531425a, 1450)
    struct.pack_into('<I', data, 4, 1430)  # same C7 grouped layout, in memory only
    d = decode(data, board=0xc7)
    n = d['frames']
    assert {f'frames={n}', f"gen={d['generation']}"} <= words
    assert not d['truncated'] and not d['failed']
    rt = d['runtime']
    assert rt['sent'] == rt['retired'] and rt['result'] == 1
    assert not any(rt[k] for k in ('video_error', 'window_error', 'sink_error', 'plan_error'))
    ticks = ack_cycles(data, n, 1430)
    gaps = [v/84000 for v in ticks]
    times = [v/84000 for v in accumulate(ticks)]
    assert len(gaps) == n and abs(times[-1]-d['last_ack_ms']) < 10 and 59900 < times[-1] < 60100

    def window(a, b):
        h = [x for x, t in zip(gaps, times) if a*1000 <= t < b*1000]
        return dict(start_s=a, end_s=b, acks=len(h), fps=round(len(h)/(b-a), 3),
                    max_ms=round(max(h), 3), over60=sum(x > 60 for x in h))

    # Relative phases come from the detailed 84 MHz probes. Only the
    # absolute timestamp is reconstructed from quantized ACK intervals.
    samples = []
    for p in d['peaks']:
        if p['first']:
            continue
        i = p['frame']-1
        assert abs(gaps[i]-p['gap_ms']) < 0.05
        fields = ('to_commit_ms', 'commit_to_seal_ms', 'seal_entry_to_wire_done_ms',
                  'wire_done_to_ack_ms')
        assert abs(sum(p[k] for k in fields)-p['gap_ms']) < 0.001
        samples.append(dict(at_s=round(times[i]/1000, 6), **p))

    # Each gap over 250 ms is a candidate transition, not a room marker.
    # Keep every long follow-up in the next 15 ACKs, including outliers.
    events = []
    excluded = []
    for i in range(1, n):
        if gaps[i] <= 250:
            continue
        after = [dict(offset=j-i, at_ms=round(times[j]-times[i], 3), gap_ms=round(gaps[j], 3))
                 for j in range(i+1, min(i+16, n)) if gaps[j] > 60]
        events.append(dict(frame=i+1, begin_s=round(times[i-1]/1000, 5),
                           end_s=round(times[i]/1000, 5), gap_ms=round(gaps[i], 3),
                           following=after))
        excluded.append((times[i-1]-400, times[i]+600))
    steady = [gaps[i] for i in range(1, n)
              if all(times[i] <= a or times[i-1] >= b for a, b in excluded)]
    fields = [round(v/16.639) for v in gaps]
    starts = [round(times[i]/1000, 5) for i in range(1, n-2)
              if fields[i:i+3] == [4, 3, 1]]
    return dict(acks=n, elapsed_ms=round(times[-1], 3), fps60=round(n/60, 3),
                runtime=rt, partial=d['partial'], first_ms=round(gaps[0], 3),
                over60=sum(v > 60 for v in gaps[1:]), max_ms=round(max(gaps[1:]), 3),
                windows=[window(a, a+5) for a in RATES]+[window(56, 58), window(46, 58)],
                tail_bin=d['bins'][-1], start_431_s=starts, candidate_transitions=events,
                steady=dict(intervals=len(steady), ms=round(sum(steady), 3),
                            fps=round(len(steady)*1000/sum(steady), 3),
                            over60=sum(v > 60 for v in steady), max_ms=round(max(steady), 3)),
                details=samples)


def run_reference():
    import ladder_lag1449 as ladder
    import probe_surom1085 as ref
    rom = DL/'nes9/Lagrange Point (Japan).nes'
    assert crc32(rom.read_bytes()) == 0xa1e48d00
    seed_path = OUT.parent.parent/'nes-window1447/captures/laga/lag-gameplay.bin'
    if seed_path.exists():
        seed = seed_path.read_bytes()
    else:
        seq, seed = ladder.restore.slot('lag', 'a')
        assert seq == 3
    assert sha256(seed).hexdigest() == SEED_SHA
    ref.ROOT = OUT
    fi = OUT/'tests/nes-functional'
    fi.mkdir(exist_ok=True, parents=True)
    length = 0
    inputs = []
    button = dict(u='up', l='left', d='down', r='right')
    for action in ladder.ROUTE.split(','):
        end = length + int(action[1:])
        if action[0] != 'n':
            inputs.append(f' if frame>={length} and frame<{end} then btn.{button[action[0]]}=true end')
        length = end
    assert length == 733
    lua = 'local out=assert(io.open(@OUT@,"wb"))\n' + ladder.story() + """
local frame=0
emu.addEventCallback(function()
 if not restored then return end
 local btn={}
""" + '\n'.join(inputs) + """
 emu.setInput(btn,0)
end,emu.eventType.inputPolled)
local mask=0
local chr=0
local names=0
local pal=0
emu.addMemoryCallback(function(a,v)
 if not restored then return end
 if a==0x2001 then mask=v
 elseif a==0x2007 and mask==0 then
  local addr=emu.getState()['ppu.videoRamAddr']&0x3fff
  if addr<0x2000 then chr=chr+1 elseif addr<0x3f00 then names=names+1 else pal=pal+1 end
 end
end,emu.callbackType.write,0x2001,0x2007)
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 local png=emu.takeScreenshot()
 out:write(string.format('%d %d %d %d %d %d ',frame,mask,chr,names,pal,#png),png)
 chr=0;names=0;pal=0
 if frame==@LAST@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (fi/'lag1451.lua').write_text(lua)
    ref.run_script('chr', rom, 'lag1451', OUT, disable_db=True, HEX=seed.hex(), LAST=length)


def reference():
    from PIL import Image
    raw = BytesIO((OUT/'chr.trace').read_bytes())
    records = []
    for i in range(1, 734):
        def number():
            field = bytearray()
            while True:
                v = raw.read(1)
                if v == b' ':
                    return int(field)
                assert v and v.isdigit()
                field.extend(v)
        n, mask, chr_count, names, pal, size = (number() for _ in range(6))
        png = raw.read(size)
        assert n == i and len(png) == size
        blank = len(Image.open(BytesIO(png)).convert('RGB').getcolors()) == 1
        records.append((n, mask, chr_count, blank, sha256(png).hexdigest()))
    assert not raw.read(1)
    for n, expected in {315:'4cae35fdcee0', 450:'926b22b6c06e', 555:'242da0d237cf',
                        615:'e14b467c065d', 690:'57c22abff5db'}.items():
        assert records[n-1][-1].startswith(expected)
    blanks = []
    for one_color, block in groupby(records, lambda x:x[3]):
        rows = list(block)
        if not one_color or len(rows) < 2:
            continue
        assert len({r[-1] for r in rows}) == 1
        writes = []
        for active, group in groupby(rows, lambda r:r[2] > 0):
            stamps = list(group)
            if active:
                writes.append(dict(first=stamps[0][0], last=stamps[-1][0],
                                   frames=len(stamps), bytes=sum(r[2] for r in stamps)))
        blanks.append(dict(first=rows[0][0], last=rows[-1][0], frames=len(rows),
                           chr_bursts=writes))
    assert [r['frames'] for r in blanks] == [62, 69]
    assert all([x['bytes'] for x in r['chr_bursts']] == [576, 7616] and
               r['chr_bursts'][-1]['frames'] == 24 for r in blanks)
    return blanks


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--mesen', action='store_true')
    ap.add_argument('--label', default='1450 (1)')
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    if args.mesen:
        run_reference()
    previous = json.loads((ROOT/'analysis/nes-cart1450.json').read_bytes())['metrics']['lag']['console']
    data = dict(scope='Last RUN, 60 s. ACK endpoints. Startup excluded from overall over60. '
                      '4-3-1 is rounded from ACK timing, not scanout. Steady excludes intervals '
                      'touching -400 ms to +600 ms around each >250 ms gap. Manual routes differ. '
                      'Mesen is independent, not synchronized to the physical log.',
                previous=previous, console=measure(args.label), mesen_blank=reference())
    (OUT/'metrics.json').write_text(json.dumps(data, indent=2)+'\n')
    c = data['console']
    print(c['acks'], c['elapsed_ms'], c['fps60'], c['over60'], len(c['start_431_s']),
          len(c['candidate_transitions']), c['steady'], data['mesen_blank'])
