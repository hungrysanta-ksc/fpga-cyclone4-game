# SPDX-License-Identifier: MIT
"""Audit the first E8, the actual op7 queue insertion and post-STOP recovery."""
from pathlib import Path
import json
import sys
from unittest.mock import patch

import report_nes_joint1287 as ref
from report_nes_joint1287 import read, records, stats, ms
from report_nes_joint1292 import sources, detail
from run_nes_joint1293 import ROOT, PREV, links
from receiver_nes_joint1292 import build, old
from report_nes_joint1291 import coverage

CHOICE='credit'


def pressure(d,rows,i):
    t0=rows[i-1]['pub']
    e9=[ms(int(t)-t0) for g,t,_,op,n,_ in records(d,'spi.csv')
        if int(g)==i+1 and op=='233']
    waits=[(ms(int(t)-t0),ms(int(e)-int(t))) for g,b,t,e in records(d,'grants.csv')
           if int(g)==i+1 and int(e)-int(t)>50000]
    a=rows[i]
    return dict(e9=e9,rom_waits_over_50k=waits,seal=ms(a['seal']-t0),
                publish=ms(a['pub']-t0),ack=ms(a['ack']-t0))


def compare(mode,scene,lead):
    stage=scene=='stage'
    tag=f'-{mode}-{scene}dwt-{lead}'
    paths={'1292':PREV/('late_stride'+tag)}
    names=['observe','fast','lead','credit','ready','suffix']
    if mode=='release':names+=['pair','tail']
    paths.update({n:ROOT/(n+tag) for n in names})
    prior=read(Path(__file__).resolve().parents[1]/'analysis/nes-window1292.json')['cases'][tag[1:].replace('dwt','')]
    before,prev=stats(paths['1292'])
    out={}
    for n,d in paths.items():
        s,r=stats(d)
        z=out[n]=ref.inspect(d,stage,before,prev)
        z['fps_gain']=round(z['fps']-out['1292']['fps'],6)
        z['joint_gain']=z['fps_gain']>0 and z['ack_gain_ms']>0 and not z['late']
        z['changes']={a['frame']:diff for i,a in enumerate(r) if i>=1 and
                      (diff:=a['vb']-r[i-1]['vb']-prev[i]['vb']+prev[i-1]['vb'])}
        if n in ('1292',CHOICE):
            z['vs_older']={}
            for key in ('1286','1291'):
                v=prior[key]
                assert z['ppu_hash']==v['ppu_hash'] and z['rom_reads']==v['rom_reads']
                z['vs_older'][key]=dict(fps_gain=round(z['fps']-v['fps'],6),
                                        ack_gain_ms=ms(v['last_ack']-z['last_ack']),
                                        vblanks_saved=v['vblanks']-z['vblanks'])
            z['pressure']={r[i]['frame']:pressure(d,r,i) for i in
                           ((3,18,44,47) if stage else (7,15))}
            assert z['latest']<=246
        if not stage:continue
        z['protected_frames']={i:z['intervals'][str(i)] for i in (921,947,948,970)}
        del z['intervals']
        w=z['timeline']
        w['detail']=detail(d,r,lead)
        w['pub_line']=r[66]['pub_line']
        polls=[(int(t),bytes.fromhex(h)) for g,t,k,h in records(d,'responses.csv') if g=='67' and k in ('225','232')]
        first=w['detail']['first']
        seen=[]
        for t,h in polls:
            if h[0]==7 and len(h)==16:break
            if len(h)==20 and h[1]==0xd7 and h[6]:
                if int.from_bytes(h[14:18],'little')==first['token']:seen.append((t,h[6:18]))
        assert seen and all(x==seen[0][1] for _,x in seen)
        w['valid_before_submit']=[ms(t-r[65]['pub']) for t,_ in seen]
        w['ready_gain_clocks']=out['1292']['timeline']['detail']['ready']-w['detail']['ready']
        w['first_e8_gain_clocks']=out['1292']['timeline']['detail']['polls'][-1]-w['detail']['polls'][-1]
        if n!=CHOICE:continue
        ends=[int(y) for g,t,v,y,k,a in records(d,'cpu.csv') if g!='1' and k=='enddma']
        z['last_dma_line']=max(ends)
        assert min(ends)>=225 and max(ends)<262
        assert z['protected'] and w['interval']==2 and w['pub_line']<=246 and max(x[0] for x in w['dma'])==2
        assert [x[3] for x in w['dma'] if x[0]==1][:2]==[384,192]
        assert [x[3] for x in w['dma']][-7:]==[1152,64,64,64,64,2,112]
        base=out['1292']['timeline']
        w['returns_gain_ms']=[round(b-a,4) for a,b in zip(w['returns'],base['returns'],strict=True)]
        w['first_e8_gain_ms']=round(base['detail']['first']['e8']-first['e8'],4)
        if mode=='release':
            if lead==24:assert min(w['returns_gain_ms'])>0
            else:assert w['first_e8_gain_ms']>0
            w['dma_source']=sources(d,r)
            assert len(seen)==2
    return out


def guards():
    arm,board=links(CHOICE)
    assert (board/'body.bin').read_bytes()==build(bytearray((old.OLD/old.GATE/'body.bin').read_bytes()),board.name)
    with patch.object(ref,'ROOT',ROOT):
        g=ref.safety(CHOICE,preclaim='early5',receiver=board,arm=arm,
                     program_hash='e0d49e6c7afe4486eb615dc17965ca3044fc8980b8c0687eb22a8789fa8c6166',
                     held='held02')
    g['coverage_model']=coverage()
    owned={}
    for gen in (9,):
        d=ROOT/f'{CHOICE}owned{gen}'
        e=[x for x in records(d,'cpu.csv') if x[0]==str(gen)]
        last=max(i for i,x in enumerate(e) if x[4]=='head')
        assert e[last][5]=='10' and e[-1][4]=='ack' and e[-1][5].startswith('e40a')
        assert any(x[4]=='read' for x in e[last:])
        assert e[-2][4]=='stop' and all(x[4] not in ('dma','ppu','consume') for x in e[last:])
        owned[gen]=e[-1][5]
    g['owned_column_stop']=owned
    for test,cut in [('latchedstop','request1290'),('progress_stop','progress')]:
        events=[x for x in records(ROOT/CHOICE/test,'cpu.csv') if x[0]=='67']
        requested=next(i for i,x in enumerate(events) if x[4]==cut)
        stop=next(i for i,x in enumerate(events) if x[4]=='stop')
        assert requested<stop and all(x[4] in ('stop','map') for x in events[stop:])
        assert not any(x[4] in ('dma','consume','brightness','ppu') for x in events[requested:])
        quiet=int(events[-1][1])-int(events[stop][1])
        assert quiet>=2*ref.old.PERIOD
        g[test]=dict(request_line=int(events[requested][3]),quiet=quiet,
                     sample_clocks=int(events[stop][1])-int(events[requested][1]))
    pinned=read(ROOT/(CHOICE+'pin6')/'rejected.json')
    error=bytes.fromhex(pinned['arm_error'])
    assert error[2:4]==bytes([67,0]) and error[7:10]==bytes([1,6,1])
    assert pinned['frame']==971
    g['pinned_mismatch']=pinned
    return g


def main(dest):
    results={f'{mode}-{scene}-{lead}':compare(mode,scene,lead)
             for mode in ('release','debug') for scene in ('stage','title') for lead in (24,6)}
    data=dict(scope='CPI3 ARM / SPI driver / recorded ROM grants / Mesen 65816. DMA source, size, relative VBlank, start/end line. Positive gain = earlier. 971 event times in ms from 970 publish. Detail ready/polls/wait/setup_gaps/span in master clocks. Title changes use replay frame labels 905..925. Changes include cold interval 906, stage FPS and VBlank count exclude 905 and 906. Setup gaps include service, alignment and refresh between VRAM bursts.',
              candidate=CHOICE,guards=guards(),free_B=read(links(CHOICE)[1]/'build.json')['physical_free_B'],
              cases=results)
    Path(dest).write_text(json.dumps(data,indent=1)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':main(sys.argv[1])
