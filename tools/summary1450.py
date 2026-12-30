# SPDX-License-Identifier: MIT
"""Private console recordings and non-ROM summary of 1450 experiments."""
from itertools import accumulate
from pathlib import Path
import json,struct,re
from hashlib import sha256
from decode_cart1155 import decode,ack_cycles
from prepare_cart1450 import OUT,BASE,ARM,PREV,MODES


def load(path):
    return json.loads(path.read_bytes())


def lag_record(edition):
    dl=Path.home()/'Downloads'
    game,=[p for p in dl.glob(f'nes-game-last-debug{edition}*.txt')
           if 'id=c7 crc=a1e48d00' in p.read_text()]
    status=game.read_text().split()
    assert {'err=0','rt=1','video=0','stop=1','base=1'}<=set(status)
    def read(kind,ext):
        return game.with_name(game.stem.replace('game-last',kind)+'.'+ext).read_bytes()
    last=re.findall(rb'stage=DISPLAY_STOPPED (\d+)/(\d+)',read('progress','txt'))[-1]
    assert tuple(map(int,last))==struct.unpack_from('<III',read('stop','bin'))[::2]
    data=bytearray(read('frame','bin'))
    assert struct.unpack_from('<II',data)==(0x3531425a,edition)
    struct.pack_into('<I',data,4,1430)  # Same grouped stats layout, in memory only.
    d=decode(data,board=0xc7)
    n=d['frames']
    assert f'frames={n}' in status
    pending=d['runtime']['sent']-d['runtime']['retired']
    assert 0<=pending<=4
    assert not d['failed'] and not d['truncated']
    gaps=[v/84000 for v in ack_cycles(data,n,1430)]
    times=list(accumulate(gaps))
    assert abs(times[-1]-d['last_ack_ms'])<10
    def window(a,b):
        return sum(a<=t<b for t in times)
    return dict(acks=n,outstanding_at_stop=pending,elapsed_ms=round(times[-1],2),acks56_58=window(56000,58000),
                acks55_60=window(55000,60000),over60=sum(g>60 for g in gaps[1:]),
                late_gaps_ms=[round(g,2) for g,t in zip(gaps,times) if t>=55000 and g>150],
                worst_ms=round(max(gaps[1:]),2),worst_end_s=round(times[gaps.index(max(gaps[1:]))]/1000,4),
                details=len(d['peaks']),detail_last_s=round(times[d['peaks'][-1]['frame']-1]/1000,4))


def lag():
    roots={'1448':BASE,'candidate':ARM,'second':PREV}
    links={v+'-'+m:sha256((a/m/'link/src/obj-nes-100/sd2snes.elf').read_bytes()).hexdigest()
           for v,a in roots.items() for m in MODES}
    masks=load(OUT/'lag/windows.json')
    assert len({r['pixels_cgram'] for r in masks.values()})==1
    scenes={}
    for k in ('','mixed-','reentry-','ladder-','84-reentry-','b5-reentry-','bf-reentry-'):
        d=load(OUT/f'lag-tests/equivalent-weave-vs-{k}comparison.json')
        assert d['links']==links and d['guards'] and d['rebase_guard']
        v=d['versions']
        for test in v.values():
            assert test['debug']==test['release']
            for i,run in enumerate(test['debug']):
                baseline=v['1448']['debug'][i]
                assert all(run[q]==baseline[q] for q in ('pixels_cgram','outputs'))
        scenes[k.strip('-') or 'directed']={label:r['debug'][1]['warm'] for label,r in v.items()}
    windows={}
    for name,r in roots.items():
        w=masks[r.parent.name+'-'+r.name]
        assert all(w['elf'][m]==links[name+'-'+m] for m in MODES)
        windows[name]=w['rows']
    assert windows['candidate'][2:4]==[28,28] and windows['second'][2:4]==[56,56]
    result={}
    for scene in ('reentry','reentry_q9'):
        info={}
        for version,k in [('1448','ref'),('second','weave'),('candidate','trial')]:
            rows=[]
            for h in [4000,*range(8000,28000,1000)]:
                entry=load(OUT/'consumer'/scene/f'{scene}-{k}_spi-{h}-16.json')
                assert entry['elf']==links[version+'-debug'] and len(entry['rows'])==2
                rows.append(entry['summary'])
            info[version]={q:round(sum(r[q] for r in rows),4) for q in
                           ('vblank','pending_bytes','after246','from_anchor_ms','seal_to_display_ms')}
            info[version]['latest_line']=max(r['last_line'] for r in rows)
            info[version]['counts']=[r['vblank'] for r in rows]
        assert info['candidate']['vblank']<info['second']['vblank']
        result[scene]=info
    return dict(console={v:lag_record(v) for v in (1448,1449)},linked=links,arm=scenes,window_rows=windows,
                paired_65816=result,units='21 independent phases per queue, 2 changes each, not measured FPS')


def battle():
    root=OUT/'battle'
    comp=load(root/'compare.json')['shared']
    assert comp['visual']['601']['mismatch']==0 and comp['irq_off']==[138]
    assert comp['apu_matched'] and comp['apu_writes']==10 and comp['timing_matched']
    rtl=(root/'shared/replay-1338-dqk-vsim.log').read_text(errors='replace')
    assert 'PASS replay normal=224 blank=0 raw=0 clip=0 valid=1' in rtl
    iso=load(root/'isolated.json')
    assert iso['stock']['writes']==0 and iso['native']['audio_frames']==224
    assert iso['native']['writes']==iso['linear']['writes']==1839
    display=load(root/'shared/display.json')
    assert display['frames']==3 and display['full_descriptor_count']
    return dict(snapshot=comp,isolated=iso,display=display)


def palace():
    root=OUT/'palace'
    report={}
    for k in ('right','south','zhang','guard'):
        rows=load(root/f'{k}.json')
        assert max(r[2] for r in rows)<=32
        report[k]=dict(samples=len(rows),model_max_before=max(r[1] for r in rows),
                       model_max_after=max(r[2] for r in rows),before_above32=sum(r[1]>32 for r in rows))
    assert report['zhang']['before_above32']>0
    for key,name in [('right','right3980'),('south','south4290'),('zhang','zhang5340')]:
        for version in ('capture','fixed'):
            log=(root/version/('replay-1338-'+name+'-vsim.log')).read_text(errors='replace')
            match=re.search(r'CAPTURE pins=77151 owned=1 valid=(\d) errors=(\w+) patcherr=00 rows=224 groups=(\d+)',log)
            assert match and (root/version/(name+'-pins.txt')).read_bytes()==(root/(name+'-pins.txt')).read_bytes()
            ok,err,groups=match.groups()
            if key=='zhang' and version=='capture':
                assert ok=='0' and int(err,16)==0x800
            else:
                assert ok=='1' and int(err,16)==0
            report[key][version]=dict(groups=int(groups),valid=int(ok),error=int(err,16))
    assert 'PASS dirty restore all 16 byte lanes, 255 masks and BG exclusions' in (root/'fixed/guard-vsim.log').read_text(errors='replace')
    partial=(OUT/'partial.log').read_text()
    for key,size in [('right',55),('south',38)]:
        hashes=[]
        for flag in ('False','True'):
            section=partial.split(f'TEST {key} {flag} {size} ')[1].split('TEST')[0]
            for m in MODES:
                hashes.append(section.split(m+' ')[1].split()[0])
        assert len(set(hashes))==1 and len(hashes[0])==64
        report[key].update(distinct_backgrounds=size,background_sha256=hashes[0])
    shots=(OUT/'restore.log').read_text()
    assert 'frames 9 bg_groups [27, 27, 29]' in shots
    debug,release=[shots.split(m+' ')[1].splitlines()[0] for m in MODES]
    assert debug==release
    report['display_sha256']=debug.split()[0]
    return report


def summary():
    return dict(lag=lag(),battle=battle(),palace=palace())


if __name__=='__main__':
    results=summary()
    print(results['lag']['console'])
    print(results['palace'])
