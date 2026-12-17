# SPDX-License-Identifier: MIT
"""1291. Use the measured DMA order, not packet size, to count raw rows."""
from pathlib import Path
import json
import sys
from unittest.mock import patch

import report_nes_joint1287 as ref
from report_nes_joint1288 import receipts
from report_nes_joint1287 import read, records, stats, digest, ms
from run_nes_joint1291 import ROOT, ARM, link
from receiver_nes_joint1291 import CASES, receiver, old

CHOICE='mask'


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
    assert [x[:3] for x in dma[-6:]]==[[0x6961+64*i,64,2] for i in (1,3,4,5)]+[[0x6000,2,3],[0x6200,112,3]]
    return dma


def compare(mode,scene,lead):
    stage=scene=='stage'
    tag=f'{mode}-{scene}dwt-{lead}'
    paths={'1286':ref.BASE/('yieldmap-'+tag),'1290':ARM/('parallel-'+tag)}
    detailed=stage and mode=='release'
    if detailed:paths['runs']=ARM/('runs-'+tag)
    paths.update({n:ROOT/(n+'-'+tag) for n in (CASES if detailed else [CHOICE])})
    before,rows=stats(paths['1286'])
    out={}
    for n,d in paths.items():
        s,r=stats(d)
        z=ref.inspect(d,stage,before,rows)
        out[n]=z
        if n==CHOICE:
            ends=[int(y) for g,t,v,y,k,a in records(d,'cpu.csv') if g!='1' and k=='enddma']
            assert min(ends)>=225 and max(ends)<262 and z['latest']<=246
            z['last_dma_line']=max(ends)
        if not stage:continue
        z['protected_frames']={i:z['intervals'][str(i)] for i in (921,947,948,970)}
        del z['intervals']
        z['changes']={a['frame']:diff for i,a in enumerate(r) if i>=3 and
                      (diff:=a['vb']-r[i-1]['vb']-rows[i]['vb']+rows[i-1]['vb'])}
        w=z['timeline']
        w['ack_gain_971_ms']=ms(rows[66]['ack']-r[66]['ack'])
        w['after_vb2']=sum(x[-1] for x in w['dma'] if x[0]>2)
        assert sum(x[-1] for x in w['dma'])==r[66]['dma']
        if n in ('1290',CHOICE):
            w['first_tile']=receipts(d,r)[0]
            w['e8_to_first_hit']=[]
            for g,t,op,h in records(d,'responses.csv'):
                if g=='67' and op=='232':
                    w['e8_to_first_hit'].append(ms(int(t)-r[65]['pub']))
                    if bytes.fromhex(h)[6]:break
            assert w['e8_to_first_hit'][-1]==w['first_tile']['e8']
        if n in ('1286','1290'):continue
        previous=out['1290']['timeline']
        w['return_gain_vs_1290_ms']=[round(a-b,4) for a,b in zip(previous['returns'],w['returns'],strict=True)]
        z['joint_pass']=(z['protected'] and not z['late'] and w['interval']==2
                         and [x[-1] for x in w['dma'] if x[0]==1][:2]==[384,192]
                         and min(w['return_gain_vs_1290_ms'])>=0
                         and z['fps']>out['1286']['fps'] and z['ack_gain_ms']>0)
        if n!=CHOICE:continue
        assert z['protected'] and z['vblanks']<before['vblanks'] and z['ack_gain_ms']>0
        if detailed:
            w['dma_source']=sources(d,r)
            assert w['after_vb2']==114 and w['seal']<previous['seal']
        # Separate earlier or later display of 970 from latency within 971.
        z['local_gain_971_ms']=ms((rows[66]['ack']-rows[65]['pub'])-(r[66]['ack']-r[65]['pub']))
    return out


def coverage():
    # Independent bit-vector oracle for the two width transitions in $28a3.
    # Include a 256-unit count, crossing the byte at every possible bit.
    count=0
    for start in range(8):
        for length in range(1,1025):
            remaining=length
            bit=mask=1<<start
            out=bytearray()
            while remaining:
                remaining-=1
                if remaining:
                    bit<<=1
                    mask|=bit
                    if mask<256:continue
                out.append(mask&255)
                bit=mask=1
            assert int.from_bytes(out,'little')==((1<<length)-1)<<start
            count+=1
    return count


def guards():
    board=ROOT/CHOICE
    assert (board/'body.bin').read_bytes()==receiver(bytearray((old.OLD/old.GATE/'body.bin').read_bytes()),CHOICE)
    with patch.object(ref,'ROOT',ROOT):
        g=ref.safety(CHOICE,preclaim='head12dwt',receiver=board,arm=link(CHOICE),
                     program_hash='1a7aa02da24e702a5c3a4c3e20e214fa0f3060086ce4c772629f5b5f110b85cd',
                     held='held04')
    g['coverage_model']=coverage()
    # The old generation 8 preclaim trigger now fires after the header.
    # Record the distinct owned STOP ACKs as well as the true g12 preclaim.
    owned={}
    for gen in (5,6,8,9,15):
        d=ROOT/f'{CHOICE}owned{gen}'
        e=[x for x in records(d,'cpu.csv') if x[0]==str(gen)]
        last=max(i for i,x in enumerate(e) if x[4]=='head')
        assert e[last][5]=='10' and e[-1][4]=='ack' and e[-1][5].startswith('e40a')
        assert any(x[4]=='read' for x in e[last:])
        assert e[-2][4]=='stop' and all(x[4] not in ('dma','ppu','consume') for x in e[last:])
        owned[gen]=e[-1][5]
    g['owned_column_stop']=owned
    for test,cut in [('latchedstop','request1290'),('progress_stop','progress')]:
        events=[x for x in records(board/test,'cpu.csv') if x[0]=='67']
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
    data=dict(scope='CPI3 ARM / SPI driver / recorded ROM grants / Mesen 65816. DMA source, size, relative VBlank, start/end line. Positive gain = earlier.',
              candidate=CHOICE,guards=guards(),receivers={n:read(ROOT/n/'build.json')['physical_free_B'] for n in CASES},
              cases=results)
    Path(dest).write_text(json.dumps(data,indent=1)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':main(sys.argv[1])
