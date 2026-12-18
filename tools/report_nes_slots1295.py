# SPDX-License-Identifier: MIT
"""Check both links against 1294 with identical ROM opportunities and input."""
from collections import Counter
import csv
import json
import sys
from pathlib import Path
from stage_nes_slots1295 import ROOT, SUB
from report_nes_slots1294 import profile, ROOT as BASE, STRIDE, digest, MASTER, screen

WATCH = (921,947,948,970,971)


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
        maps = []
        for h in heads:
            if h[:2]==b'\x02\x02':
                start = int.from_bytes(h[10:12],'little')
                length = int.from_bytes(h[12:14],'little')
                assert start%64==length%64==0 and 0 < length <= 192 and start+length<=4096
                maps.extend(range(start//64,(start+length)//64))
        assert len(set(maps))==len(maps)
        first=[int(x[5])%65536 for x in cpu if int(x[0])==i+1 and x[4]=='dma' and int(x[2])==a['vb']+1]
        result[b['frame']]=dict(first_dma=first,map_rows=sorted(maps),
            packet_order=[f"m{int.from_bytes(h[10:12],'little')}" if h[:2]==b'\x02\x02' else
                          f"t{int.from_bytes(h[14:16],'little')}" if h[0]==7 else str(h[0]) for h in heads])
    return result


def compare(name,mode,scene,lead):
    suffix=f'-{mode}-{scene}dwt-{lead}'
    old=BASE/(('1440-1' if scene=='stage' else '197-1')+'-warm'+suffix)
    new=ROOT/name/(name+suffix)
    ref,original=profile(old)
    s,rows=profile(new)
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
        for g,n in ((947,6),(970,5),(971,5)):
            assert after[g]['packet_order'][1:n+1]==[f'm{2048+192*j}' for j in range(n)]
            assert after[g]['first_dma'][0]>=960 and sum(after[g]['first_dma'])>=192*n
            assert list(range(32,56))==[i for i in after[g]['map_rows'] if 32<=i<56]
        s['events']=after
        ref['events']=before
    return dict(previous=ref,current=s)


def safety(path):
    r=json.loads((path/('safety02' if path.name=='z18' else 'safety01')/'guards.json').read_text())
    assert r['sd']['menu_released'] and set(r['menu'])=={'exit','resume','load','turbo'}
    for mode in ('debug','release'):
        assert len(r[mode]['restarts'])==2
        assert r[mode]['bad_identity']
        assert r[mode]['firmware']['flash_bytes']==(path/SUB/mode/'link/src/obj-nes-100/sd2snes.bin').stat().st_size
        for row in r[mode]['restarts']:
            assert row['no_publish'] and row['cold_map_bytes']==[4096,4096]
        assert {'crc','coverage','ack','token','stop'} <= set(r[mode]['guards'])
    cuts={}
    for name,event in [('latchedstop','request1290'),('progress_stop','progress')]:
        rows=[x for x in csv.reader((path/name/'cpu.csv').read_text().splitlines()) if x[0]=='67']
        wanted=next(i for i,x in enumerate(rows) if x[4]==event)
        stop=next(i for i,x in enumerate(rows) if x[4]=='stop')
        assert stop>wanted and not any(x[4] in ('dma','ppu','consume') for x in rows[stop:])
        sizes=[int(x[5])%65536 for x in rows[:stop] if x[4]=='dma']
        assert sizes==([960] if event=='progress' else [])
        cuts[name]=int(rows[stop][1])-int(rows[wanted][1])
    return dict(guards=r['debug']['guards'],cold_bytes=[4096,4096],menu=r['menu'],
                sd_released=r['sd']['menu_released'],stop_detection_clocks=cuts)


def main(dest):
    # Require one fixed policy per link across both phases and scenes.
    chosen={'release':'o18','debug':'z18'}
    data=dict(candidate=chosen,scope='Linked ARM CPI3, modeled queue, periodic 1294 warm grants and Mesen 1292. No board FPS.',
              detail_fields=['gap','max_rom_wait_clocks','first_e9_from_previous_publication',
                             'seal_head_from_previous_publication','seal_vblank_delta','seal_line',
                             'first_vblank_bytes','remaining_bytes','public_line'],
              sink=digest(STRIDE/'sink-program.hex'),links={},cases={})
    totals={}
    data['controls']={}
    for name in ('n18','g18','z18','o18','pair'):
        for mode in (('release',) if name=='g18' else ('release','debug')):
            for lead in (24,6):
                s,_=profile(ROOT/name/f'{name}-{mode}-stagedwt-{lead}')
                data['controls'][f'{name}-{mode}-{lead}']={
                    'vblanks':s['vblanks'],'latest':s['latest'],'ack':s['last_ack'],
                    'gaps':[s['detail'][g][0] for g in (947,970,971)]}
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
    data.update(safety={k:safety(ROOT/k) for k in chosen.values()},cadence_30=screen(totals))
    data['common_policy_pass']={
        name:all(c['latest']<=246 and c['gaps']==[2,2,2]
                 for key,c in data['controls'].items() if key.startswith(name+'-'))
        for name in ('n18','z18','o18','pair')}
    dest.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
