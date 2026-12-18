# SPDX-License-Identifier: MIT
"""Compare receiver-only changes with 1297. No clock offsets or phase selection."""
from collections import Counter
import csv
from difflib import SequenceMatcher
import json
from pathlib import Path
import sys
from unittest.mock import patch

import report_nes_slots1297 as prior
from receiver_nes_slots1298 import ROOT, ARM, build, old
from report_nes_slots1294 import profile, digest, MASTER, screen

CANDIDATE='idlemapbatch2'
RECOVER=(914,922,937,939)
PROTECT=(931,938,947,955,963,970,971)
WATCH=RECOVER+PROTECT+(952,)
LINK=ARM/'six'/prior.SUB


def blank2(folder, rows):
    """From VBlank start to the next VBlank start, pair every DMA with its end."""
    i=next(i for i,b in enumerate(rows) if b['frame']==952)
    vb=rows[i-1]['vb']+2
    cpu=list(csv.reader((folder/'cpu.csv').read_text().splitlines()))
    log=[(k,int(t),int(x),int(line)) for g,t,v,line,k,x in cpu
         if int(g)==i+1 and k in ('dma','enddma') and int(v)==vb]
    assert log and [e[0] for e in log]==['dma','enddma']*(len(log)//2)
    desc=[e[2] for e in log[::2]]
    assert all(d>>16==e[2] for d,e in zip(desc,log[1::2]))
    waits=[b[1]-a[1] for a,b in zip(log[1::2],log[2::2])]
    assert min(waits)>=0 and all(a[1]<b[1] for a,b in zip(log[::2],log[1::2]))
    return dict(descriptors=desc,bytes=[d&65535 for d in desc],start_line=log[0][3],
                waits=waits,spill_bytes=sum(int(x)&65535 for g,t,v,line,k,x in cpu
                   if int(g)==i+1 and k=='dma' and int(v)>vb))


def compare_wait(before,after):
    a,b,n=SequenceMatcher(None,before['descriptors'],after['descriptors'],autojunk=False).find_longest_match()
    assert n>=2
    sums=[sum(d['waits'][start:start+n-1]) for start,d in [(a,before),(b,after)]]
    return dict(previous=before,current=after,common_bytes=before['bytes'][a:a+n],
                matched_gap_clocks=sums,saved_clocks=sums[0]-sums[1])


def demand(folder):
    return Counter(g for g,token,start,end in csv.reader((folder/'grants.csv').read_text().splitlines()))


def compare(mode,scene,lead):
    suffix=f'-{mode}-{scene}dwt-{lead}'
    ref=ARM/'six'/('six'+suffix)
    run=ROOT/CANDIDATE/(CANDIDATE+suffix)
    a,original=profile(ref,WATCH)
    b,rows=profile(run,WATCH)
    assert a['rom_reads']==b['rom_reads'] and demand(ref)==demand(run)
    assert a['ppu_hash']==b['ppu_hash'] and b['latest']<=246
    for left,right in zip(original,rows,strict=True):
        for field in ('frame','ppu','fast'):
            assert left.get(field)==right.get(field),(right['frame'],field)
        if left.get('columns')==right.get('columns'):
            assert (left.get('changed'),left.get('offset'))==(right.get('changed'),right.get('offset'))
        delta=abs(left['dma']-right['dma'])
        if delta:
            cols=left.get('columns') or right['columns']
            assert delta==1536-48*cols
            result_row=[left['frame'],left['dma'],right['dma'],cols]
            b.setdefault('column_or_rows',[]).append(result_row)
    b['gain_ms']=round(1000*(a['last_ack']-b['last_ack'])/MASTER,4)
    print(mode,scene,lead,a['vblanks'],b['vblanks'],b['latest'],b['fps'],b['gain_ms'],flush=True)
    result=dict(previous=a,current=b)
    if scene!='stage':
        return result
    assert b['gain_ms']>0 and b['fps']>a['fps'] and b['vblanks']<a['vblanks']
    with patch.object(prior,'WATCH',WATCH):
        before=prior.order(ref,original)
        after=prior.order(run,rows)
    for g in WATCH:
        assert before[g]['map_rows']==after[g]['map_rows']
    for g in PROTECT:
        assert b['detail'][g][0]==2,(mode,lead,g)
    if mode=='release' and lead==24:
        for g in RECOVER:
            assert a['detail'][g][0]==3 and b['detail'][g][0]==2,g
    waits=compare_wait(blank2(ref,original),blank2(run,rows))
    if mode=='release':
        assert waits['saved_clocks']>0
        assert waits['current']['spill_bytes']<waits['previous']['spill_bytes']
    print('952',waits['matched_gap_clocks'],waits['current']['spill_bytes'])
    result['second_blank_952']=waits
    return result


def control(name):
    out=[]
    for lead in (24,6):
        folder=ROOT/name/f'{name}-release-stagedwt-{lead}'
        s,rows=profile(folder,WATCH)
        ref,_=profile(ARM/'six'/f'six-release-stagedwt-{lead}',WATCH)
        assert s['ppu_hash']==ref['ppu_hash']
        out.append(dict(vblanks=s['vblanks'],latest=s['latest'],ack=s['last_ack'],
                        long=[g for g,d in s['detail'].items() if d[0]>2]))
    return out


def main(dest):
    path=ROOT/CANDIDATE
    body=build(bytearray((old.OLD/old.GATE/'body.bin').read_bytes()),CANDIDATE)
    assert body==(path/'body.bin').read_bytes() and body[0x37e:0x381]==bytes.fromhex('4caf27')
    pack=json.loads((path/'build.json').read_text())
    # The loop must never consume a full raw (384 B) or column entry
    # after a short transfer. Include all even lengths up to the cap.
    for size in range(2,385,2):
        available=480-(size+96)
        assert 0<=available<384+96 and available<1536+96
    assert pack['physical_free_B']>=0
    data=dict(candidate=CANDIDATE,scope='1297 six ARM CPI3, modeled SPI/credits, periodic 1294 warm grants, Mesen 65816. No physical FPS.',
              detail_fields=['gap','max_rom_wait_clocks','first_e9_from_previous_publication',
                             'seal_head_from_previous_publication','seal_vblank_delta','seal_line',
                             'first_vblank_bytes','remaining_bytes','public_line'],
              sink=digest(path/'sink-program.hex'),encoded=pack['encoded_B'],free=pack['physical_free_B'],
              links={},cases={})
    totals={}
    for mode in ('release','debug'):
        binary=LINK/mode/'link/src/obj-nes-100/sd2snes.bin'
        assert binary.stat().st_size<=212992
        data['links'][mode]=dict(crc_cases=prior.check_crc(binary),size=binary.stat().st_size,sha256=digest(binary))
        for scene in ('stage','title'):
            for lead in (24,6):
                key=f'{mode}-{scene}-{lead}'
                case=data['cases'][key]=compare(mode,scene,lead)
                if scene=='stage':
                    totals[key]=(68,case['current']['vblanks'])
    # The linked binaries live under 1297. Guard results and STOP cuts belong to this ROM.
    with patch.object(prior,'SUB',LINK.resolve()):
        data['safety']=prior.safety(path)
    data['release_controls']={name:control(name) for name in ('row','map','idlemap2','idlemapgroup')}
    other='idlemapgroup'
    s,_=profile(ROOT/other/(other+'-debug-stagedwt-24'),WATCH)
    assert s['detail'][938][0]==3
    data['rejected_debug_938']=s['detail'][938]
    data['cadence_30']=screen(totals)
    dest.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
