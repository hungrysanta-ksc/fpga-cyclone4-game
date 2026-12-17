# SPDX-License-Identifier: MIT
"""Correlate an actual abort with separate, deliberately bounded title tests."""
from pathlib import Path
import csv, json, re, sys, zipfile
from test_nes_title1274 import CASES, read
from package_nes_trace1270 import read_trace

def hardware(logs,n):
    def source(kind,ext):
        return (logs/f'nes-{kind}-debug{n}.{ext}').read_bytes()
    sig=read_trace(source('frame','bin'))
    assert sig['rejected']==sig['after'] and sig['rejected']['crc_ok'] and sig['after']['fault']
    assert sig['rejected']['token']==sig['next_token']
    assert sig['output']['crc_ok'] and not sig['output']['fault']
    assert int(sig['observer_word'],16)==int.from_bytes(source('stop','bin')[38:40],'little')
    game=source('game-last','txt')
    assert b'id=95 crc=5a04eed7' in game and b'rom=0' in game and b'rt=4 rx=21' in game
    assert f"frames=2 gen={sig['generation']} stop=1".encode() in game
    times={k:int(t) for k,t in re.findall(rb'stage=(\w+).*?elapsed_ms=(\d+)',source('progress','txt'))}
    assert times[b'MENU_PREPARED']>times[b'STOP_DONE']>=times[b'DISPLAY_STOPPED']
    sig.update(display_ms=times[b'DISPLAY_STOPPED']-times[b'DISPLAY_NEXT'],menu_prepared=True)
    return sig

def report(root,logs):
    hw={str(n):hardware(logs,n) for n in [1272,1273]}
    assert [r['generation'] for r in hw.values()]==[3,142]
    assert hw['1273']['output']['restart']==1 and hw['1273']['last_bus']=='0xa187'
    ref=root/'ref04'
    src=root.parent/'nes-window1273/fit01/inputs'
    window=(src/'nes_window1207.sv').read_text()
    assert 'overflow=running && !cold && offer && tail>=128' in window
    assert 'plans<32' in (src/'nes_port1207.sv').read_text()
    old=root.parent/'nes-cart1160'
    candidate=root.parent/'nes-window1272/obj/debug/candidate'
    assert b'nes-cart1160\\debug\\link\\src\\nes_planner211.c' in (candidate/'nes_planner211.o').read_bytes()
    runtime=(candidate/'nes_native_runtime165.c').read_text()
    assert 'if(cold1246.serial==2)return direct1248(s);' in runtime
    fast=runtime.split('static bool direct1248(')[1].split('static bool rebuild1246(')[0]
    assert 'r->raster[0]' in fast and 'cgram' not in fast and 'hdma+6' in fast
    packs=[old/'NES-1160-DEBUG-SD-ROOT.zip',root.parent/'nes-window1273/handoff/NES-1273-SMB3-J-DEBUG-SD-ROOT.zip']
    with zipfile.ZipFile(packs[0]) as a,zipfile.ZipFile(packs[1]) as b:
        counts=[sum(k.startswith('sd2snes/nes-') and k.endswith('.bi3') for k in z.namelist()) for z in [a,b]]
        assert a.read('sd2snes/nes-m4b.bi3')!=b.read('sd2snes/nes-m4b.bi3')
    raw=(ref/'title.bin').read_bytes()
    assert len(raw)==480*2372
    frames={i+1:raw[i*2372:(i+1)*2372] for i in range(480)}
    def delta(a,b):return sum(x!=y for x,y in zip(a,b,strict=True))
    def changes(i,start,end):return delta(frames[i-1][start:end],frames[i][start:end])
    assert all(changes(f,32,2080)==32 for f in range(172,196)) and changes(196,32,2080)==21
    assert changes(197,0,32)==5
    cols=[list(map(int,r)) for r in csv.reader((ref/'columns.csv').read_text().splitlines()) if r]
    assert len(cols)==51 and not any(r[1] for r in cols)
    fine={}
    flat=read(ref/'fetches.bin',fine)
    assert all(flat[f]==flat[171] for f in range(172,310))
    assert [fine[f] for f in range(305,311)]==[0,3,6,1,4,7]
    log=(ref/'prefix.log').read_text(errors='replace')
    runs=re.findall(r'RESULT1274 changes=(\d+) accepted=(\d+) overflow=(\d+) reader=(\d+) consumed=(\d+)',log)
    assert log.count('PASS1274')==len(runs)==2*len(CASES) and 'Fatal:' not in log
    cases=[]
    for i,(prev,now) in enumerate(CASES):
        n=delta(flat[prev],flat[now])
        for mode in range(2):
            values=list(map(int,runs[2*i+mode]))
            assert values[:4]==[n,min(128,n),int(n>128),mode]
            assert 0<values[4]<=min(128,n) if mode else values[4]==0
        cases.append(dict(target_bank_frame=prev,source_frame=now,changed_bytes=n,
                          written_in_both=min(128,n),fast_reader_consumed=values[4],overflow=n>128,stop_invalidated=True))
    return dict(hardware=hw,nes_bi3_debug_1160_1273=counts,
                reference=dict(rom_crc32='5a04eed7',input='none',frames=480,stable_fetch_frames=len(flat),
                    first_palette_change_after_13=next(i for i in range(14,441) if changes(i,0,32)),
                    changed_palette_bytes_197=changes(197,0,32),
                    top_fine_y_305_310=[fine[f] for f in range(305,311)],
                    samples=len(cols),longest_near_white_run=max(r[3] for r in cols),
                    bg_keys={str(i):len(set(flat[i])) for i in (305,310,320,328,350)}),
                questa=cases,limits=['Reference frame numbers are not hardware generations.',
                    'Fixed 33 columns, 29 groups, common attributes, one split line excluded.',
                    'Pre-resident CHR keys, no OBJ, immediate history memory, idle vs fast bus reader, no real CPU or final ACK.',
                    'Overflow reproduced independently. First hardware fault is not latched.'])
if __name__=='__main__':
    root,logs=map(Path,sys.argv[1:])
    print(json.dumps(report(root,logs),indent=2))
