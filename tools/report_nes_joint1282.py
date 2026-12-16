# SPDX-License-Identifier: MIT
"""Compare split requests with the same clocked 1280 baseline and measure overlap."""
import csv,json,sys
from pathlib import Path
from unittest.mock import patch
from stage_nes_joint1282 import ROOT,parent,TRIALS
from report_nes_joint1281 import ms,stats,fit,audit
from run_nes_joint1276 import LINE,PERIOD
from test_nes_service509_schedule import Calendar

def read(p):
    return json.loads(p.read_text())

def records(folder,name):
    with (folder/name).open() as f:yield from csv.reader(f)

def timeline(folder,rows,lead):
    # The calendar is periodic. Each returned integer completion has a unique
    # grant in its epoch, even when the request was rounded for CSV output.
    cal=Calendar(folder/'rom03')
    phase=-(lead+15)*LINE
    response={end:start for start,end in cal.pairs}
    assert len(response)==len(cal.pairs)
    block=[]
    for g,n,t,u in records(folder,'grants.csv'):
        if g!='43' or n!='2':continue
        epoch,rel=divmod(int(u)-phase,cal.period)
        grant=response[rel]+epoch*cal.period+phase
        assert int(t)<=grant<int(u)
        block.append((int(t),grant,int(u)))
    assert len(block)==16
    heads=[];acks=[];dma=[];pending=None
    for g,t,vb,line,k,a in records(folder,'cpu.csv'):
        if g!='43':continue
        if k=='head':heads.append(int(t))
        if k=='ack':acks.append(int(t))
        if k=='dma':
            assert pending is None
            pending=(int(t),int(vb),int(line),int(a))
        if k=='enddma':
            start,v,l,arg=pending
            assert start<int(t) and arg>>16==int(a)
            if arg==24*65536+1536:
                assert v==int(vb) and 225<=l<=int(line)<262
                dma.append((start,int(t),v,l,int(line)))
            pending=None
    sends=[];plans=[];checks=[]
    for g,t,k,b in records(folder,'responses.csv'):
        if g!='43' or k=='208':continue
        if k=='225':sends.append((int(t),bytes.fromhex(b)))
        if k=='233':plans.append(int(t))
        if k=='232':checks.append((int(t),bytes.fromhex(b)))
    assert len(heads)==len(sends)==len(acks) and pending is None
    assert all(t<=h<a for (t,b),h,a in zip(sends,heads,acks))
    page=[i for i,(t,b) in enumerate(sends) if b[:2]==bytes([2,2]) and int.from_bytes(b[10:12],'little')>=2048]
    assert len(page)==8
    for k,i in enumerate(page):
        assert sends[i][1][10:14]==(2048+192*k).to_bytes(2,'little')+bytes([192,0])
    first,last=sends[page[0]][0],acks[page[-1]]
    tile=[t for t,b in sends if b[0]==7]
    assert len(tile)==2 and plans[1]<=block[0][0]
    saved=next(b for t,b in reversed(checks) if t<plans[1])
    pinned=plans[1]<tile[0] and saved[6]==1
    if pinned:
        assert saved[3]==1 and saved[4:6]==bytes([0,1])
        again=[b for t,b in checks if plans[1]<t<tile[0]]
        assert again and all(b[6:18]==saved[6:18] for b in again)
        assert saved[12:14]==bytes([43,0])
    r=rows[42];prev=rows[41]
    def at(x):return ms(x-prev['pub'])
    assert len(dma)<=1
    full=None
    if dma:
        t,end,v,l,end_line=dma[0]
        assert last<t
        # Use the actual calendar, including an epoch wrap. A grant here
        # is a possible port slot even if the producer did not use it.
        from bisect import bisect_left
        epoch,rel=divmod(t-phase,cal.period)
        before=bisect_left(cal.starts,rel)
        if not before:epoch-=1
        prior=phase+epoch*cal.period+cal.starts[before-1]
        following=phase+cal.select(t-phase)[0]
        assert prior<t<=following
        full=dict(last_slot_before_ms=at(prior),first_slot_at_or_after_ms=at(following),
                  start_ms=at(t),end_ms=at(end),line=l,end_line=end_line,
                  vb_after_previous=v-prev['vb'],before_seal=end<r['seal'],
                  grants_during_DMA=sum(t<=grant<end for req,grant,u in block))
    return dict(pinned=pinned,E9_ms=list(map(at,plans)),tile_E1_ms=list(map(at,tile)),
        map_first_ms=at(first),map_last_return_ms=at(last),rom_first_ms=at(block[0][1]),
        rom_last_ms=at(block[-1][2]),rom_max_wait_ms=ms(max(g-t for t,g,u in block)),
        grants_during_map_delivery=sum(first<=g<last for t,g,u in block),full_map_dma=full,
        seal_head_ms=at(r['seal']),interval=r['vb']-prev['vb'],pub_line=r['pub_line'],ack_ms=at(r['ack']))

def compare(mode,part,lead,trials):
    src=parent.ROOT/f'base-{mode}-{part}dwt2-{lead}'
    base,ref=stats(src)
    stage=part=='stage'
    result={}
    for name in ['base']+trials:
        if name=='base':
            folder=ROOT/f'base-release-stagedwt-{lead}' if mode=='release' and stage else src
        else:folder=ROOT/f'{name}+page02-{mode}-{part}dwt-{lead}'
        s,rows=stats(folder)
        if name=='base':assert ref==rows
        assert s['mode']==mode and s['lead']==lead and s['title']==(not stage)
        assert s['rom_reads']==base['rom_reads']
        if folder.parent==ROOT:
            assert sum(1 for _ in records(folder,'grants.csv'))==s['rom_reads']
        for i,(x,y) in enumerate(zip(rows,ref,strict=True)):
            for k in ('ppu','frame','columns','offset','changed'):
                assert x.get(k)==y.get(k),(name,mode,lead,i,k)
        z=result[name]={k:s[k] for k in ('first_two_lines','vblanks','late','max_line','last_ack','ppu_hash')}
        z['ack_gain_ms']=ms(base['last_ack']-s['last_ack'])
        z['changed_e1_sizes']=sum(x['e1']!=y['e1'] for x,y in zip(rows,ref))
        z['held']=audit(folder,rows,'ownership',require_dma=stage)
        if name in ('base','flex','paced'):
            z['misses']=s['misses']
            z['deltas']=[]
            for j in range(1 if not stage else 3,len(rows)):
                def mark(seq):
                    r,prev=seq[j],seq[j-1]
                    return dict(interval=r['vb']-prev['vb'],seal_ms=ms(r['seal']-prev['pub']),
                                line=r['pub_line'],ack_ms=ms(r['ack']-prev['pub']))
                x,y=mark(ref),mark(rows)
                if x['interval']!=y['interval']:
                    z['deltas'].append(dict(frame=j+(905 if stage else 1),base=x,trial=y))
        if stage:
            z['fps']=s['fps']
            if name!='base' or mode=='release':
                z['f947']=timeline(folder,rows,lead)
    return result

def safety(trial,held_name='stopdwt',idle_name='preclaimdwt',client='page02'):
    g=read(ROOT/f'{trial}guarddwt/guards.json')
    assert g['client']==client and g['sd']['menu_released']
    assert set(g['menu'])=={'load','turbo','exit','resume'}
    for m in ('release','debug'):
        assert g[m]['firmware']['free']>=0 and g[m]['bad_identity']
        assert set(g[m]['guards'])=={'ack','coverage','crc','ineligible','missing_target','stop','token'}
        assert len(g[m]['restarts'])==2
        for r in g[m]['restarts']:
            assert r['no_publish'] and r['stop_ack']=='e403' and r['cold_map_bytes']==[4096,4096]
    bad=read(ROOT/f'{trial}faultdwt/results.json')
    assert {k:v[:4] for k,v in bad.items()}==dict(stale='e00a',cross='e00a',omitted='e00a',stop='e40a')
    held=read(ROOT/f'{trial}{held_name}/stop.json')
    for op in (5,9):
        for after in (0,1):
            r=held[f'op{op}-{after}']
            assert r['no_publish'] and r['prior_dma']==after and r['ack'].startswith(f'e4{op:02x}')
    idle=list(records(ROOT/f'{trial}{idle_name}','cpu.csv'))
    at=next(i for i,x in enumerate(idle) if x[4]=='stop')
    assert idle[at-1][4:]==['head','10'] and all(x[4] in ('stop','map') for x in idle[at:])
    dt=int(idle[-1][1])-int(idle[at][1])
    assert dt>=2*PERIOD
    corrupt=read(ROOT/('swap01' if trial=='flex' else trial+'mismatchdwt')/'rejected.json')
    state=bytes.fromhex(corrupt['arm_error'])
    assert state[8:10]==bytes([6,1]) and state[2:4]==bytes([43,0]) and state[14:16]==bytes([0,2])
    return dict(guard=g,fault=bad,stop=held,preclaim_ms=ms(dt),corrupt=corrupt)

def main(dest):
    full=['flex','paced']
    trials=list(TRIALS)
    checks={trial:safety(trial) for trial in full}
    with patch.object(fit,'ROOT',parent.ROOT):
        board=fit.timing('fit02','page02')
    cases={}
    for m in ('release','debug'):
        for scene in ('stage','title'):
            for lead in (24,6):
                case=compare(m,scene,lead,trials if m=='release' else full+['receipt'])
                cases[f'{m}-{scene}-{lead}']=case
                if m=='release' and scene=='stage':
                    for name in full:
                        t=case[name]['f947']
                        assert t['pinned'] and t['grants_during_map_delivery']==16
                        dma=t['full_map_dma']
                        assert dma['vb_after_previous']==1 and dma['before_seal']
                        assert dma['first_slot_at_or_after_ms']>dma['end_ms'] and not dma['grants_during_DMA']
                        assert not case[name]['changed_e1_sizes']
                        assert t['interval']==2 and t['pub_line']<=246
    def passes(k,name):
        x=cases[k][name]
        return (not x['late'] and max(x['first_two_lines'])<=246 and x['ack_gain_ms']>=0 and
                ('title' in k or x['fps']>cases[k]['base']['fps'] and x['ack_gain_ms']>0))
    ok=[n for n in trials if all(passes(k,n) for k in cases if k.startswith('release'))]
    print('release simultaneous passes',ok)
    result=dict(scope='1280 DWT active, ARM 3 CPI, modeled ROM slots, Mesen 65816, separate title and stage',
                keeper='1280' if not ok else None,simultaneous_passes=ok,checks=checks,prior_fit=board,cases=cases)
    dest.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':main(Path(sys.argv[1]))
