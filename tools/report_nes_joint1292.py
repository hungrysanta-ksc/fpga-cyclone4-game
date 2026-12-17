# SPDX-License-Identifier: MIT
"""1292. Use the measured DMA order, not packet size, to count raw rows."""
from pathlib import Path
import json
import sys
from unittest.mock import patch

import report_nes_joint1287 as ref
from report_nes_joint1288 import receipts
from report_nes_joint1287 import read, records, stats, digest, ms
from run_nes_joint1292 import ROOT, OLD, links
from receiver_nes_joint1292 import build, old
from report_nes_joint1291 import coverage

CHOICE='late_stride'


def sources(d,rows):
    td=d.with_name(d.name.replace('stagedwt-', 'stagedwttrace-'))
    for f in ('spi.csv','responses.csv','grants.csv','run.json'):
        assert digest(td/f)==digest(d/f)
    e=list(records(td,'cpu.csv'))
    assert [x for x in e if x[4]!='source1290']==list(records(d,'cpu.csv'))
    dma=[]
    for i,(g,t,v,y,k,a) in enumerate(e):
        if g!='67' or k!='dma':continue
        assert e[i-1][4]=='source1290' and e[i+1][4]=='enddma'
        dma.append([int(e[i-1][5]),int(a)&65535,int(v)-rows[65]['vb'],int(y),int(e[i+1][3])])
    assert [r[:3] for r in dma[:2]]==[[0x5800,384,1],[0x930,192,1]]
    assert dma[-7][:3]==[0x5980,1152,2]
    assert [x[:3] for x in dma[-6:]]==[[0x6961+64*i,64,2] for i in (1,3,4,5)]+[[0x6000,2,2],[0x6200,112,2]]
    return dma


def detail(d,r,lead):
    t0=r[65]['pub']
    log=d.with_name(d.name.rsplit('-',1)[0]+'.log')
    # The first discontiguous successor closes the open BG run.
    done=[int(l.split()[-1]) for l in log.read_text().splitlines()
          if l.startswith('descriptor 2352 192 ')]
    assert len(done)==2
    ready=done[(24,6).index(lead)]
    polls=[]
    for g,t,op,h in records(d,'responses.csv'):
        if g=='67' and op=='232':
            polls.append(int(t))
            if bytes.fromhex(h)[6]:break
    first=receipts(d,r)[0]
    assert ms(polls[-1]-t0)==first['e8'] and polls[-2]<ready<=polls[-1]
    vb=[x for x in records(d,'cpu.csv') if x[0]=='67' and int(x[2])==r[65]['vb']+2]
    starts=[int(x[1]) for x in vb if x[4]=='dma' and int(x[5])>>16==24]
    ends=[int(x[1]) for x in vb if x[4]=='enddma' and x[5]=='24']
    assert len(starts)==len(ends)
    return dict(first=first,ready=ready-t0,polls=[p-t0 for p in polls],wait=polls[-1]-ready,
                setup_gaps=sum(a-b for a,b in zip(starts[1:],ends[:-1])),
                span=ends[-1]-starts[0],ack_line=r[66]['line'])


def compare(mode,scene,lead):
    stage=scene=='stage'
    tag=f'{mode}-{scene}dwt-{lead}'
    paths={'1286':ref.BASE/('yieldmap-'+tag),'1291':OLD/('mask-'+tag)}
    if stage:
        names=['original_stride','stride','late_strideppu','late_stridebyte','late_stridebyteppu']
        if mode=='release':
            names+=['mask','late_mask','split_stride','late_cursor']
            for file in ('run.json','cpu.csv','spi.csv','responses.csv','grants.csv'):
                assert digest(ROOT/('original_mask-'+tag)/file)==digest(paths['1291']/file)
        paths.update({n:ROOT/(n+'-'+tag) for n in names})
    paths[CHOICE]=ROOT/(CHOICE+'-'+tag)
    before,rows=stats(paths['1286'])
    _,prev=stats(paths['1291'])
    out={}
    for n,d in paths.items():
        s,r=stats(d)
        z=out[n]=ref.inspect(d,stage,before,rows)
        z['gain_vs_mask_ms']=ms(prev[-1]['ack']-r[-1]['ack'])
        if not stage:continue
        z['protected_frames']={i:z['intervals'][str(i)] for i in (921,947,948,970)}
        del z['intervals']
        z['changes_vs_mask']={a['frame']:diff for i,a in enumerate(r) if i>=3 and
                              (diff:=a['vb']-r[i-1]['vb']-prev[i]['vb']+prev[i-1]['vb'])}
        w=z['timeline']
        w['local_gain_ms']=ms(prev[66]['ack']-prev[65]['pub']-r[66]['ack']+r[65]['pub'])
        w['pub_line']=r[66]['pub_line']
        w['after_vb2']=sum(x[-1] for x in w['dma'] if x[0]>2)
        assert sum(x[-1] for x in w['dma'])==r[66]['dma']
        if mode=='release' and n!='1286':
            w['detail']=detail(d if n!='1291' else ROOT/('original_mask-'+tag),r,lead)
        if n!=CHOICE:continue
        ends=[int(y) for g,t,v,y,k,a in records(d,'cpu.csv') if g!='1' and k=='enddma']
        z['last_dma_line']=max(ends)
        assert min(ends)>=225 and max(ends)<262 and z['latest']<=246
        assert z['protected'] and w['interval']==2 and not w['after_vb2']
        assert [x[3] for x in w['dma'] if x[0]==1][:2]==[384,192]
        assert [x[3] for x in w['dma']][-7:]==[1152,64,64,64,64,2,112]
        assert z['fps']>out['1286']['fps'] and z['ack_gain_ms']>0
        if mode=='release':
            w['dma_source']=sources(d,r)
            assert z['fps']>out['1291']['fps'] and z['gain_vs_mask_ms']>0
            if lead==6:assert w['detail']['wait']<out['1291']['timeline']['detail']['wait']
    assert out[CHOICE]['latest']<=246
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
    return g


def main(dest):
    results={f'{mode}-{scene}-{lead}':compare(mode,scene,lead)
             for mode in ('release','debug') for scene in ('stage','title') for lead in (24,6)}
    data=dict(scope='CPI3 ARM / SPI driver / recorded ROM grants / Mesen 65816. DMA source, size, relative VBlank, start/end line. Positive gain = earlier. E8 times in master clocks from 970 publish. Setup gaps include service, alignment and refresh between VRAM bursts.',
              candidate=CHOICE,guards=guards(),free_B=read(links(CHOICE)[1]/'build.json')['physical_free_B'],
              cases=results)
    Path(dest).write_text(json.dumps(data,indent=1)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':main(sys.argv[1])
