# SPDX-License-Identifier: MIT
"""Check both links against 1295 with identical ROM opportunities and input."""
from collections import Counter
import csv
import json
import sys
from pathlib import Path
from stage_nes_slots1295 import ROOT as BASE
from stage_nes_slots1296 import ROOT, SUB
from report_nes_slots1294 import profile, STRIDE, digest, MASTER, screen

TARGET = (931,955,963)
WATCH = TARGET + (921,947,948,970,971)


def order(folder, rows):
    requests = list(csv.reader((folder/'responses.csv').read_text().splitlines()))
    cpu = list(csv.reader((folder/'cpu.csv').read_text().splitlines()))
    result = {}
    for i,b in enumerate(rows):
        if b['frame'] not in WATCH:
            continue
        a = rows[i-1]
        heads = [bytes.fromhex(x) for g,t,op,x in requests if int(g)==i+1 and op=='225']
        assert heads[0][0]==1 and heads[-1][0]==3
        acks=[(int(v),int(l),bytes.fromhex(x)) for g,t,v,l,k,x in cpu if int(g)==i+1 and k=='ack']
        maps = []
        right = []
        for h,(vb,line,ack) in zip(heads,acks,strict=True):
            assert ack==bytes([int(h[0]==3),h[0]])+h[2:10]+b'\x65\x9a'
            if h[:2]==b'\x02\x02' and vb==a['vb'] and int.from_bytes(h[10:12],'little')>=2048:
                right.append((line,int.from_bytes(h[12:14],'little')))
            if h[:2]==b'\x02\x02':
                start = int.from_bytes(h[10:12],'little')
                length = int.from_bytes(h[12:14],'little')
                assert start%64==length%64==0 and 0 < length <= 192 and start+length<=4096
                maps.extend(range(start//64,(start+length)//64))
        assert len(set(maps))==len(maps)
        first=[int(x[5])%65536 for x in cpu if int(x[0])==i+1 and x[4]=='dma' and int(x[2])==a['vb']+1]
        blank=[(int(l),k,int(x)%65536 if k=='dma' else int(x[:4],16) if k=='ack' else int(x))
               for gen,t,v,l,k,x in cpu if int(gen)==i+1 and int(v)==a['vb']+1 and
               int(l)>=225 and k in ('head','ack','dma','progress')]
        result[b['frame']]=dict(first_dma=first,map_rows=sorted(maps),blank=blank,
            right_bytes_acked_before_blank=sum(n for line,n in right),
            last_right_ack_line=right[-1][0] if right else None,
            packet_order=[f"m{int.from_bytes(h[10:12],'little')}" if h[:2]==b'\x02\x02' else
                          f"t{int.from_bytes(h[14:16],'little')}" if h[0]==7 else str(h[0]) for h in heads])
    return result


def compare(name,mode,scene,lead):
    suffix=f'-{mode}-{scene}dwt-{lead}'
    prior='o18' if mode=='release' else 'z18'
    old=BASE/prior/(prior+suffix)
    new=ROOT/name/(name+suffix)
    ref,original=profile(old,WATCH)
    s,rows=profile(new,WATCH)
    assert s['rom_reads']==ref['rom_reads'] and s['ppu_hash']==ref['ppu_hash']
    def demand(d):
        return Counter(g for g,token,start,end in csv.reader((d/'grants.csv').read_text().splitlines()))
    assert demand(old)==demand(new)
    for a,b in zip(original,rows,strict=True):
        for key in ('frame','ppu','columns','changed','offset','fast'):
            assert a.get(key)==b.get(key),(key,b['frame'])
        delta=abs(a['dma']-b['dma'])
        if delta:
            assert delta==1536-48*b['columns'],(b['frame'],delta)
    s['gain_ms']=round(1000*(ref['last_ack']-s['last_ack'])/MASTER,4)
    print(name,mode,scene,lead,ref['vblanks'],s['vblanks'],s['latest'],s['fps'],s['gain_ms'])
    assert s['latest']<=246
    if scene=='stage':
        assert s['vblanks']<ref['vblanks'] and s['gain_ms']>0
        before=order(old,original)
        after=order(new,rows)
        for g in WATCH:
            assert before[g]['map_rows']==after[g]['map_rows'],g
            assert s['detail'][g][0]==2,(name,mode,lead,g)
        for g,n in ((931,6),(955,6),(963,5),(947,6),(970,5),(971,5)):
            assert after[g]['packet_order'][1:n+1]==[f'm{2048+192*j}' for j in range(n)]
            assert after[g]['first_dma'][0]>=960
            if g in TARGET:
                assert after[g]['first_dma'][0]==1152
                assert any(k=='progress' for _,k,_ in after[g]['blank'])
                if mode=='release':
                    assert not before[g]['first_dma'] and ref['detail'][g][0]==3
            assert list(range(32,56))==[i for i in after[g]['map_rows'] if 32<=i<56]
        s['events']=after
        ref['events']=before
    return dict(previous=ref,current=s)


def safety(path):
    r=json.loads((path/'safety01'/'guards.json').read_text())
    assert r['sd']['menu_released'] and set(r['menu'])=={'exit','resume','load','turbo'}
    for mode in ('debug','release'):
        assert len(r[mode]['restarts'])==2
        assert r[mode]['bad_identity']
        assert r[mode]['firmware']['flash_bytes']==(path/SUB/mode/'link/src/obj-nes-100/sd2snes.bin').stat().st_size
        for row in r[mode]['restarts']:
            assert row['no_publish'] and row['cold_map_bytes']==[4096,4096]
        assert {'crc','coverage','ack','token','stop'} <= set(r[mode]['guards'])
    cuts={}
    for case in ('map','progress','pause_map','pause_progress'):
        name='stop_'+case
        gen=27 if case.startswith('pause') else 67
        event='progress' if case.endswith('progress') else 'request1290'
        assert len((path/name/'records.jsonl').read_text().splitlines())==gen-1
        rows=[x for x in csv.reader((path/name/'cpu.csv').read_text().splitlines()) if int(x[0])==gen]
        wanted=next(i for i,x in enumerate(rows) if x[4]==event)
        stop=next(i for i,x in enumerate(rows) if x[4]=='stop')
        assert stop>wanted and not any(x[4] in ('dma','ppu','consume') for x in rows[stop:])
        sizes=[int(x[5])%65536 for x in rows[:stop] if x[4]=='dma']
        assert sizes==([1152] if event=='progress' else [])
        cuts[name]=int(rows[stop][1])-int(rows[wanted][1])
    return dict(guards=r['debug']['guards'],cold_bytes=[4096,4096],menu=r['menu'],
                sd_released=r['sd']['menu_released'],stop_detection_clocks=cuts)


def main(dest):
    # Require one fixed policy per link across both phases and scenes.
    chosen=dict.fromkeys(('release','debug'),'both')
    data=dict(candidate="z18 + bounded map wait + overlap + forward copy",scope='Linked ARM CPI3, modeled queue, periodic 1294 warm grants and Mesen 1292. No board FPS.',
              detail_fields=['gap','max_rom_wait_clocks','first_e9_from_previous_publication',
                             'seal_head_from_previous_publication','seal_vblank_delta','seal_line',
                             'first_vblank_bytes','remaining_bytes','public_line'],
              sink=digest(STRIDE/'sink-program.hex'),links={},cases={})
    totals={}
    for mode,name in chosen.items():
        binary=ROOT/name/SUB/mode/'link/src/obj-nes-100/sd2snes.bin'
        assert binary.stat().st_size<=212992
        data['links'][mode]=dict(size=binary.stat().st_size,sha256=digest(binary))
        for scene in ('stage','title'):
            for lead in (24,6):
                key=f'{mode}-{scene}-{lead}'
                case=data['cases'][key]=compare(name,mode,scene,lead)
                if scene=='stage':
                    totals[key]=(68,case['current']['vblanks'])
    data.update(safety=safety(ROOT/'both'),cadence_30=screen(totals))
    dest.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
