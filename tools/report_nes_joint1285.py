# SPDX-License-Identifier: MIT
"""Verify the same receiver and ARM link across both leads and scenes."""
import json
import sys
from pathlib import Path
from unittest.mock import patch

from receiver_nes_joint1285 import ROOT, BASE, OLD, GATE, SAMPLE
from report_nes_joint1276 import MASTER, stats, digest
from report_nes_joint1282 import records, read, audit, timeline, ms, fit
import report_nes_joint1282 as old

def safety():
    name="gate"
    client=GATE
    with patch.object(old,'ROOT',ROOT):
        x=old.safety(name,'held02','idledwt',client)
    q=read(ROOT/(name+'queueddwt')/'stop.json')
    assert q['queued'] and q['ack'].startswith('e409') and not q['published']
    for i in (0,1):
        v=x['stop'][f'op2-{i}']
        assert v['ack'].startswith('e402') and v['no_publish'] and v['prior_dma']==i
    for op in (2,5,9):
        for i in (0,1):
            dirname='held02'
            events=list(records(ROOT/(name+dirname)/f'op{op}-{i}','cpu.csv'))
            stop=next(j for j,e in enumerate(events) if e[4]=='stop')
            head=max(j for j,e in enumerate(events[:stop]) if e[4]=='head')
            assert events[head][5]==str(op) and events[-1][5].startswith(f'e4{op:02x}')
            assert sum(e[4]=='heldDMA' for e in events[head:stop])==i
            assert not any(e[4] in ('ppu','dma') for e in events[stop:])
    dup=list(records(ROOT/'gateduplicate02','cpu.csv'))
    cut=next(j for j,e in enumerate(dup) if e[4:]==['duplicate','87'])
    assert dup[-1][4]=='ack' and dup[-1][5].startswith('e007')
    assert not any(e[4] in ('consume','ppu','dma') for e in dup[cut:])
    x['duplicate_slot87']=dup[-1][5]
    x['queued_stop']=q
    x['program_hash']=digest(ROOT/client/'sink-program.hex')
    x['free_B']=read(ROOT/client/'build.json')['physical_free_B']
    assert x['free_B']>=0
    return x


def page(events,r,g,probe,split=False):
    # g is the wire generation, frame 905 is generation 1.
    f,prev=r[g-1],r[g-2]
    hits=[i for i,e in enumerate(events) if e[0]==str(g) and
          e[4]=='dma' and int(e[5])==24*65536+1536]
    if split:
        assert not hits
        parts=[(int(v)-prev['vb'],int(l),int(a)%65536)
               for n,t,v,l,k,a in events if n==str(g) and k=='dma'
               and int(t)>prev['pub'] and int(a)//65536==24]
        j=next(i for i,x in enumerate(parts) if x[-1]==1152)
        assert [x[-1] for x in parts[j:j+2]]==[1152,384]
        return dict(split_vb_line_bytes=parts[j:j+2])
    assert len(hits)==1
    i=hits[0]
    _,t,v,l,_,_=events[i]
    end=events[i+1]
    assert end[4:]==['enddma','24'] and end[2]==v
    z=dict(vb=int(v)-prev['vb'],lines=[int(l),int(end[3])],
           start_ms=ms(int(t)-prev['pub']),before_seal=int(end[1])<f['seal'])
    if probe:
        cand=next(e for e in reversed(events[:i]) if e[4]=='candidates')
        z['pending']=cand[5]
        assert cand[0]==str(g) and cand[5].startswith('5640:64/5800:1536')
        assert events[i+2][4:]==['retire',str(0x5800)]
        assert z['vb']==2 and z['before_seal'] and 225<=int(l)<=int(end[3])<262
    return z


def compare(mode,scene,lead):
    stage=scene=='stage'
    trace=stage and mode=='release'
    tag=f'{mode}-{scene}dwt'
    base=BASE/f'base-{tag}2-{lead}'
    ref,r0=stats(base)
    cases={'1280':base,'1284':OLD/f'row+bitspairtablerows-{tag}-{lead}',
           '1285':ROOT/f"row+{GATE}-{tag}{'group' if trace else ''}-{lead}"}
    if trace:
        for ctrl,suffix in [('scan01',''),('shortlimit',''),('shortlimitdirect','x'),
                            (SAMPLE,'group'),(SAMPLE+'cost','group')]:
            cases[ctrl]=ROOT/f'row+{ctrl}-{tag}{suffix}-{lead}'
    out={}
    for key,d in cases.items():
        s,r=stats(d)
        assert (s['mode'],s['title'],s['lead'])==(mode,not stage,lead)
        assert ref['driver']==s['driver'] and ref['rom_reads']==s['rom_reads']
        if d!=base:
            assert sum(1 for _ in records(d,'grants.csv'))==s['rom_reads']
        for x,y in zip(r,r0,strict=True):
            for k in ('ppu','frame','columns','offset','changed'):
                assert x.get(k)==y.get(k),(tag,key,k)
        a=r[2:] if stage else r
        z=out[key]={k:s[k] for k in ('vblanks','last_ack','late','rom_reads','ppu_hash')}
        z.update(fps=round(MASTER*(len(a)-1)/(a[-1]['pub']-a[0]['pub']),6),
                 ack_gain_ms=ms(ref['last_ack']-s['last_ack']),
                 latest=max(x['pub_line'] for x in r))
        z['gap_line']={str(g+904 if stage else g):[r[g-1]['vb']-r[g-2]['vb'],r[g-1]['pub_line']]
            for g in ((11,17,33,34,43,44,66,67,68) if stage else (10,))}
        z['joint_gain']=z['fps']>out['1280']['fps'] and z['ack_gain_ms']>0
        if key=='1285':
            z['ownership']=audit(d,r,'ownership',require_dma=stage,extra=('2',))
            if stage:
                p=z['page947']=timeline(d,r,lead)
                if trace:
                    assert p['pinned'] and p['grants_during_map_delivery']==16
                    assert p['full_map_dma']['vb_after_previous']==1 and p['full_map_dma']['before_seal']
                    assert all(z['gap_line'][i][0]==2 for i in ('921','947','948'))
                else:
                    assert all(z['gap_line'][i][0]<=out['1284']['gap_line'][i][0]
                               for i in ('921','947','948'))
            assert z['joint_gain'] and z['latest']<=246
        if stage and key in ('1284','1285'):
            probe=trace and key=='1285'
            folder=ROOT/f'row+{GATE}-{tag}probe-{lead}' if probe else d
            if probe:
                assert read(folder/'run.json')['frames']==r
            events=list(records(folder,'cpu.csv'))
            z['map1536']={str(g+904):page(events,r,g,probe,
                split=(key,mode,lead,g)==('1284','debug',24,66)) for g in (66,67)}
            if key=='1285':
                assert all(x['vb']==2 and x['before_seal'] for x in z['map1536'].values())
            if probe:
                for label,entry in z['map1536'].items():
                    entry['gain_ms']=round(out['1284']['map1536'][label]['start_ms']-entry['start_ms'],4)
                    assert entry['gain_ms']>0
        if trace and key in ('1285',SAMPLE,SAMPLE+'cost'):
            z['group']=[[int(n)+904,int(l),a] for n,t,v,l,k,a in records(d,'cpu.csv')
                        if k=='group' and n in ('28','44')]
    print(tag,lead,[(k,z['vblanks'],z['fps'],z['ack_gain_ms'],z['latest']) for k,z in out.items()],flush=True)
    return out


def main(path):
    guards=safety()
    cases={f'{m}-{scene}-{lead}':compare(m,scene,lead)
           for m in ('release','debug') for scene in ('title','stage') for lead in (24,6)}
    group=cases['release-stage-6']['1285']['group']
    i=group.index([932,225,'38f8:1488:0:8:1536'])
    assert group[i+1]==[932,225,'3927:1488:0:8:1536']
    with patch.object(fit,'ROOT',ROOT):
        board=fit.timing('fit01',GATE)
    assert board['program']==guards['program_hash']
    path.write_text(json.dumps(dict(scope='Mesen 65816, linked ARM DWT 3 CPI, recorded ROM calendar. Separate title and stage.',
        client=GATE,arm='1284 row',board=board,guards=guards,cases=cases),indent=1)+'\n',
        encoding='utf-8',newline='\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
