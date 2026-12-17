# SPDX-License-Identifier: MIT
"""1286. Keep cold, stage, title, consumer ownership and control comparisons separate."""
import json
from pathlib import Path
import sys
from unittest.mock import patch
from stage_nes_joint1286 import ROOT, PREV
from receiver_nes_joint1285 import GATE
from report_nes_joint1276 import MASTER, stats, digest
from report_nes_joint1282 import records, read, audit, ms, Calendar, LINE
import report_nes_joint1282 as old

NAME='yieldmap'


def safety():
    with patch.object(old,'ROOT',ROOT):
        x=old.safety(NAME,'held02','idledwt',GATE)
    for mode in ('release','debug'):
        obj=ROOT/NAME/'row/literal/paced/merge/B03'/mode/'link/src/obj-nes-100'
        assert digest(obj/'firmware.stm')==x['guard'][mode]['firmware']['firmware_sha256']
    q=read(ROOT/(NAME+'queueddwt')/'stop.json')
    assert q['queued'] and q['ack'].startswith('e409') and not q['published']
    x['queued_stop']=q
    for op in (2,5,9):
        for i in (0,1):
            v=x['stop'][f'op{op}-{i}']
            assert v['ack'].startswith(f'e4{op:02x}') and v['no_publish'] and v['prior_dma']==i
            events=list(records(ROOT/(NAME+'held02')/f'op{op}-{i}','cpu.csv'))
            stop=next(j for j,e in enumerate(events) if e[4]=='stop')
            head=max(j for j,e in enumerate(events[:stop]) if e[4]=='head')
            assert events[head][5]==str(op) and events[-1][5]==v['ack']
            assert sum(e[4]=='heldDMA' for e in events[head:stop])==i
            assert not any(e[4] in ('ppu','dma') for e in events[stop:])
    dup=list(records(ROOT/(NAME+'duplicate03'),'cpu.csv'))
    cut=next(i for i,e in enumerate(dup) if e[4:]==['duplicate','87'])
    assert dup[cut-1][4]=='run87'
    off,size=map(int,dup[cut-1][5].split('/'))
    assert off<=87*16<off+size and dup[-1][5].startswith('e007')
    assert not any(e[4] in ('consume','ppu','dma') for e in dup[cut:])
    x['duplicate_slot87']=[off,size,dup[-1][5]]
    x['program_hash']=digest(PREV/GATE/'sink-program.hex')
    assert x['program_hash']==read(Path(__file__).resolve().parents[1]/'analysis/nes-window1285.json')['board']['program']
    return x


def timeline(d,r):
    cpu=list(records(d,'cpu.csv'))
    wire=list(records(d,'spi.csv'))
    rom=list(records(d,'grants.csv'))
    data={}
    for i in (44,47,65,66):
        f=r[i]
        prev=r[i-1]
        g=str(i+1)
        def at(t):return ms(int(t)-prev['pub'])
        issued=[(int(sz),at(t)) for n,t,_,op,sz,_ in wire if n==g and op=='233']
        d3=[at(t) for n,t,_,op,sz,_ in wire if op=='211' and prev['pub']<int(t)<f['seal']]
        assert len(d3)==1
        wait=[(int(b),at(t),at(y)) for n,b,t,y in rom if n==g and int(y)-int(t)>4500]
        dma=[]
        for j,(n,t,v,line,k,a) in enumerate(cpu):
            if n!=g or k!='dma':continue
            end=cpu[j+1]
            assert end[0]==n and end[4]=='enddma' and int(end[1])<f['pub']
            dma.append([int(v)-prev['vb'],int(line),int(end[3]),int(a)%65536])
        assert sum(e[3] for e in dma)==f['dma']
        data[f['frame']]=dict(ready=at(prev['capture_ready']),d3=d3[0],e9=issued,
            long_requests=wait,seal=at(f['seal']),dma=dma,end=at(f['last_dma']),pub=at(f['pub']),
            ack=at(f['ack']),interval=f['vb']-prev['vb'],line=f['pub_line'])
    return data


def compare(mode,scene,lead):
    stage=scene=='stage'
    tag=f'{mode}-{scene}dwt'
    probe='group' if stage and mode=='release' else ''
    paths={'1285':PREV/f'row+{GATE}-{tag}{probe}-{lead}',NAME:ROOT/f'{NAME}-{tag}-{lead}'}
    if mode=='release':
        paths['pair']=ROOT/f'pair-{tag}-{lead}'
        if stage:paths['front']=ROOT/f'front-{tag}-{lead}'
    ref,rows=stats(paths['1285'])
    out={}
    for name,d in paths.items():
        s,r=stats(d)
        for key in ('mode','lead','title','driver','rom_reads','ppu_hash'):
            assert ref[key]==s[key],(tag,name,key)
        assert sum(1 for _ in records(d,'grants.csv'))==s['rom_reads']
        for x,y in zip(r,rows,strict=True):
            for k in ('ppu','frame','columns','offset','changed'):
                assert x.get(k)==y.get(k),(tag,name,k)
        a=r[2:] if stage else r
        z=out[name]={k:s[k] for k in ('vblanks','last_ack','rom_reads','ppu_hash','wire_bytes','stream_hash')}
        z.update(fps=round(MASTER*(len(a)-1)/(a[-1]['pub']-a[0]['pub']),6),
                 ack_gain_ms=ms(ref['last_ack']-s['last_ack']),latest=max(x['pub_line'] for x in r))
        z['gap_line']={str(g+904 if stage else g):[r[g-1]['vb']-r[g-2]['vb'],r[g-1]['pub_line']]
            for g in ((11,17,33,34,43,44,45,48,66,67) if stage else (10,16))}
        if stage:z['timeline']=timeline(d,r)
        if name==NAME:
            assert z['fps']>out['1285']['fps'] and z['ack_gain_ms']>0
            z['ownership']=audit(d,r,'stage' if stage else 'title',require_dma=stage,extra=('2',))
            assert z['latest']<=246
            if stage:
                if mode=='release':
                    for i in (970,971):
                        a0=out['1285']['timeline'][i]
                        assert all(z['timeline'][i][k]<a0[k] for k in ('seal','end','ack'))
                    assert all(z['gap_line'][str(i)][0]==2 for i in (921,947,948,970))
                    assert any(row[0]==1 and row[-1]==1536 for row in z['timeline'][970]['dma'])
                    if lead==6:assert ref['vblanks']-z['vblanks']>=2
                z['both_two']=all(z['timeline'][i]['interval']==2 for i in (970,971))
        print(tag,lead,name,z['vblanks'],z['fps'],z['ack_gain_ms'],z['latest'],flush=True)
    if mode=='release' and stage:
        d=paths['front']
        base=read(d/'run.json')['frames'][65]['pub']
        requests=[int(t) for n,b,t,y in records(d,'grants.csv') if n=='67']
        # Latest possible start if every remaining grant were usable.
        # No setup, bank turn or consumption delay is charged in this bound.
        cal=Calendar(d/'rom03')
        phase=-(lead+15)*LINE
        epoch=(base-phase)//cal.period
        offers=sorted(g+k*cal.period+phase for k in range(epoch,epoch+2)
                      for g in cal.starts if base<g+k*cal.period+phase<base+262*LINE)
        assert len(offers)>=len(requests)>0 and offers[-1]<requests[0]
        last=offers[-len(requests)]
        out['front']['necessary971']=dict(reads=len(requests),last_possible_ms=ms(last-base),
            first_actual_ms=ms(requests[0]-base),minimum_gain_ms=ms(requests[0]-last))
    return out


if __name__=='__main__':
    data=dict(scope='Mesen 65816, linked ARM DWT at 3 CPI, recorded ROM calendar. Separate scenes. Times in ms from previous publish. DMA = relative VB, first and last lines, bytes.',
              receiver=GATE,guards=safety(),
              cases={f'{m}-{s}-{l}':compare(m,s,l) for m in ('release','debug') for s in ('stage','title') for l in (24,6)})
    Path(sys.argv[1]).write_text(json.dumps(data,indent=1)+'\n',encoding='utf-8',newline='\n')
