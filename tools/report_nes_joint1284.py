# SPDX-License-Identifier: MIT
"""Compare linked ARM and 65816 clients with the 1280/1283 DWT-on schedules."""
import json,sys
from pathlib import Path
from unittest.mock import patch
from receiver_nes_joint1284 import ROOT,BASE,ARM
from report_nes_joint1276 import MASTER,stats,digest
from report_nes_joint1282 import records,read,audit,timeline,ms
from report_nes_joint1283 import detail
import report_nes_joint1282 as old

CHECKED={'pairtable':'literal+pairtable','row':'row+bitspairtablerows'}
# Isolated control changes are not promoted by a partial title or stage run.
CONTROLS={
    'literal+bits':'st','literal+bitspage':'st','literal+bitsowned':'st',
    'literal+pairrows':'st','literal+pairtailtable':'st','literal+pairtablefence':'st',
    'literal+pairtablebound':'st','literal+bitspairtablerows':'st',
    'literal+pairrowsbeam':'st','literal+bitspairtablerowsbeam':'st',
    'full+bitspairtablerowsbeam':'s','full+bitspairtablerows':'s',
    'literal+pairowned':'s','literal+bitspairowned':'s',
    'full+page02':'st','gather+page02':'st','full+pairtable':'t',
    'row+pairtable':'st','row+page02':'t','pack+page02':'t','early+page02':'t',
    'short+page02':'t','burst+page02':'t','split+page02':'t',
    'literal+bitspairtablerowsbehind':'st','row+bitspairtablerowsbehind':'st',
    'literal+pairtablebehind':'st','literal+bitspairtablerowsbehindfill':'st',
    'row+bitspairtablerowsbehindfill':'st','row+bitspairtablerowsfill':'st',
}

def markers(d,r,g):
    z=detail(d,r,g)
    p=r[g-2]
    f=r[g-1]
    starts=[]
    head=None
    for n,t,v,l,k,a in records(d,'cpu.csv'):
        if int(n)!=g:continue
        if k=='head':head=(int(a),int(t))
        if k=='consume':
            assert head[0]==7
            z['last_tile_service_ms']=ms(int(t)-head[1])
        if k=='dma':
            size=int(a)%65536
            if (size==944 if g==10 else int(t)<f['seal']):
                starts.append([int(v)-p['vb'],int(l),size,ms(int(t)-p['pub'])])
    z['early_or_title_dma']=starts
    z['before_seal_bytes']=sum(a[2] for a in starts) if g!=10 else None
    if g==10:
        assert len(starts)==1
        z['tile_start_ms']=starts[0][3]
    return z

def compare(mode,scene,lead):
    stage=scene=='stage'
    tag=f'{mode}-{scene}dwt-{lead}'
    base=BASE/f'base-{mode}-{scene}dwt2-{lead}'
    ref,r0=stats(base)
    cases={'1280':base,'1283':ARM/('literal+page02-'+tag)}
    cases.update({k:ROOT/(name+'-'+tag) for k,name in CHECKED.items()})
    if mode=='release':
        cases.update({k:ROOT/(k+'-'+tag) for k,v in CONTROLS.items() if scene[0] in v})
    results={}
    for key,d in cases.items():
        s,r=stats(d)
        assert (s['mode'],s['title'],s['lead'])==(mode,not stage,lead)
        assert ref['driver']==s['driver'] and ref['rom_reads']==s['rom_reads']
        if d!=base:
            assert sum(1 for _ in records(d,'grants.csv'))==s['rom_reads']
        for j,(x,y) in enumerate(zip(r,r0,strict=True)):
            for k in ('ppu','frame','columns','offset','changed'):
                assert x.get(k)==y.get(k),(tag,key,j,k)
        a=r[2:] if stage else r
        z=results[key]={k:s[k] for k in ('vblanks','last_ack','first_two_lines','late','max_line')}
        z.update(fps=round(MASTER*(len(a)-1)/(a[-1]['pub']-a[0]['pub']),6),
                 ack_gain_ms=ms(ref['last_ack']-s['last_ack']))
        if stage:
            z['gaps']=[r[g-1]['vb']-r[g-2]['vb'] for g in (17,43,44)]
            z['map_first']=any(n=='43' and k=='dma' and int(a)==24*65536+1536 and
                int(v)==r[41]['vb']+1 and int(t)<r[42]['seal'] for n,t,v,l,k,a in records(d,'cpu.csv'))
        else:
            z['gaps']=[r[9]['vb']-r[8]['vb']]
        if key in CHECKED or key in ('1280','1283'):
            if key in CHECKED:
                probe=ROOT/f"literal+pairtable-{mode}-{scene}dwtprobe-{lead}"
                if mode=='release' and key=='pairtable':
                    assert read(probe/'run.json')['frames']==r
                else:
                    probe=d
                budget=[(int(n),int(l),a) for n,t,v,l,k,a in records(probe,'cpu.csv') if k=='budget']
                assert len(budget)==len(r)
                z['late_budget']=[(g,line,charge,r[g-1]['pub_line']) for g,line,charge in budget
                                  if r[g-1]['pub_line']>246]
                z['warm_raw5']=sum(1 for n,t,v,l,k,a in records(probe,'cpu.csv') if k=='raw' and a=='5/2')
            z['ppu_hash']=s['ppu_hash']
            z['rom_reads']=s['rom_reads']
            z['ownership']=audit(d,r,'ownership',require_dma=stage,extra=('2',) if key in CHECKED else ())
            z['frames']={str(g+904 if stage else g):markers(d,r,g)
                         for g in ((11,17,33,34,43,44,66,67,68) if stage else (10,))}
            if stage and key!='1280':
                z['page']=timeline(d,r,lead)
                if key in CHECKED and mode=='release':
                    t=z['page']
                    assert z['gaps']==[2,2,2] and z['map_first'] and t['pinned']
                    assert t['grants_during_map_delivery']==16 and t['full_map_dma']['before_seal']
                    assert all(z['frames'][str(i)]['line']<=246 for i in (921,947,948))
        z['schedule_pass']=bool(z['fps']>results['1280']['fps'] and z['ack_gain_ms']>0 and
            not z['late'] and max(z['first_two_lines'])<=246 and
            (not stage or z['map_first'] and z['gaps']==[2,2,2]))
    print(tag,[(k,v['fps'],v['ack_gain_ms'],v['late']) for k,v in list(results.items())[:4]],flush=True)
    return results

def safety(name):
    client=CHECKED[name].split('+')[1]
    with patch.object(old,'ROOT',ROOT):
        x=old.safety(name,'held02' if name=='row' else 'helddwt','idledwt',client)
    q=read(ROOT/(name+'queueddwt')/'stop.json')
    assert q['queued'] and q['ack'].startswith('e409') and not q['published']
    for i in (0,1):
        v=x['stop'][f'op2-{i}']
        assert v['ack'].startswith('e402') and v['no_publish'] and v['prior_dma']==i
    for op in (2,5,9):
        for i in (0,1):
            dirname='held02' if name=='row' else 'helddwt'
            events=list(records(ROOT/(name+dirname)/f'op{op}-{i}','cpu.csv'))
            stop=next(j for j,e in enumerate(events) if e[4]=='stop')
            head=max(j for j,e in enumerate(events[:stop]) if e[4]=='head')
            assert events[head][5]==str(op) and events[-1][5].startswith(f'e4{op:02x}')
            assert sum(e[4]=='heldDMA' for e in events[head:stop])==i
            assert not any(e[4] in ('ppu','dma') for e in events[stop:])
    if name=='row':
        dup=list(records(ROOT/'rowduplicate02','cpu.csv'))
        cut=next(j for j,e in enumerate(dup) if e[4:]==['duplicate','87'])
        assert dup[-1][4]=='ack' and dup[-1][5].startswith('e007')
        assert not any(e[4] in ('consume','ppu','dma') for e in dup[cut:])
        x['duplicate_slot87']=dup[-1][5]
    x['queued_stop']=q
    x['program_hash']=digest(ROOT/client/'sink-program.hex')
    x['free_B']=read(ROOT/client/'build.json')['physical_free_B']
    assert x['free_B']>=0
    return x

def main(path):
    guards={k:safety(k) for k in CHECKED}
    cases={f'{m}-{scene}-{lead}':compare(m,scene,lead)
           for m in ('release','debug') for scene in ('title','stage') for lead in (24,6)}
    for lead in (24,6):
        title=cases[f'release-title-{lead}']
        orig=title['1283']['frames']['10']
        row=title['row']['frames']['10']
        assert row['tile_start_ms']<orig['tile_start_ms'] and row['last_tile_service_ms']<orig['last_tile_service_ms']
        stage=cases[f'release-stage-{lead}']['row']
        assert all(stage['frames'][str(g)]['line']<=246 for g in (915,937,938))
    passed=[k for k in CHECKED if all(case[k]['schedule_pass'] for case in cases.values())
            and all(case[k]['frames']['10']['tile_start_ms'] < case['1283']['frames']['10']['tile_start_ms']
                    for key,case in cases.items() if 'title' in key)]
    path.write_text(json.dumps(dict(scope='Mesen with ARM DWT, 3 CPI and recorded ROM calendar. Separate title and stage samples.',
        trials=CHECKED,guards=guards,passes=passed,cases=cases),indent=2)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':main(Path(sys.argv[1]))
