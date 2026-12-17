# SPDX-License-Identifier: MIT
"""Compare 1290 DMA order, cold recovery and elapsed time with the 1286 capture."""
from pathlib import Path
import json
import sys
from unittest.mock import patch

import report_nes_joint1287 as ref
from report_nes_joint1288 import receipts, ROOT as OLD
from report_nes_joint1287 import records, stats, read, ms, digest
from stage_nes_joint1290 import ROOT, ROWS
from stage_nes_joint1289 import ROOT as PREV

NAME='parallel'

def traced(d,lead,r):
    """Same clocked execution with observers on map_word185, prefix1290 and $4302."""
    td=ROOT/f'{NAME}-release-stagedwttrace-{lead}'
    for file in ('spi.csv','responses.csv','grants.csv','run.json'):
        assert digest(td/file)==digest(d/file)
    z=list(records(td,'cpu.csv'))
    assert [x for x in z if x[4]!='source1290']==list(records(d,'cpu.csv'))
    marks=[x.split() for x in (ROOT/'trace.log').read_text().splitlines()
           if x.startswith(('prefix1290 ','rows1290 '))]
    assert len(marks)==6
    a,b,c=marks[:3] if lead==24 else marks[3:]
    count=int(a[2])
    last=list(map(int,c[1:]))
    assert a[0]==b[0]=='prefix1290' and b[2]=='0' and c[0]=='rows1290'
    assert len(last)==24 and min(last)>r[65]['pub']
    assert count>=6 and max(last[:count])<int(a[1])<int(b[1])<min(last[count:])
    dma=[]
    for i,(g,t,v,y,k,arg) in enumerate(z):
        if g!='67' or k!='dma':continue
        assert z[i-1][4]=='source1290'
        src=int(z[i-1][5])
        if 0x5800<=src<0x5e00:
            dma.append([src,int(arg)&65535,int(v)-r[65]['vb'],int(y),int(z[i+1][3])])
    assert [x[:2] for x in dma]==[[0x5800,384],[0x5980,1152]] and dma[0][2]==1
    def at(t):return ms(int(t)-r[65]['pub'])
    return dict(rows_at_offer=count,last_cell_compare_ms=list(map(at,last)),
                decision_ms=at(a[1]),resume_ms=at(b[1]),right_dma=dma)

def compare(mode,scene,lead,full=True):
    stage=scene=='stage'
    tag=f'{mode}-{scene}dwt-{lead}'
    paths={'1286':ref.BASE/('yieldmap-'+tag),'1288':OLD/('oam-'+tag)}
    trials=ROWS if full and stage and mode=='release' else [NAME]
    paths.update({n:ROOT/(n+'-'+tag) for n in trials})
    base,rows=stats(paths['1286'])
    out={}
    for n,d in paths.items():
        summary,r=stats(d)
        # The two unguarded controls replace a checked strip by full DATA.
        # Discard them from consideration even if the final PPU digest agrees.
        if n in ('prefix','two') and stage:
            mismatch=[x['frame'] for x,y in zip(r,rows,strict=True)
                      if any(x.get(k)!=y.get(k) for k in ('columns','offset','changed'))]
            if mismatch:
                assert mismatch==[957] and summary['ppu_hash']==base['ppu_hash']
                out[n]=dict(excluded_strip_change=mismatch,vblanks=summary['vblanks'],
                            interval=r[66]['vb']-r[65]['vb'])
                continue
        z=ref.inspect(d,stage,base,rows)
        out[n]=z
        if not stage:continue
        z['protected_frames']={f:z['intervals'][str(f)] for f in (921,947,948,970)}
        del z['intervals']
        z['changes']={x['frame']:delta for i,x in enumerate(r) if i>2 and
                      (delta:=x['vb']-r[i-1]['vb']-rows[i]['vb']+rows[i-1]['vb'])}
        w=z['timeline']
        w['after_vb2']=sum(x[-1] for x in w['dma'] if x[0]>2)
        assert sum(x[-1] for x in w['dma'])==r[66]['dma']
        if n in ('1286','1288'):continue
        w['queue']=receipts(d,r)
        assert [x['consume'] for x in w['queue']]==w['returns']
        w['gain_vs_1288_ms']=[round(a-b,4) for a,b in zip(out['1288']['timeline']['returns'],w['returns'],strict=True)]
        w['right_e1']=[]
        for g,t,op,h in records(d,'responses.csv'):
            if g!='67' or op!='225' or not h.startswith('0202'):continue
            b=bytes.fromhex(h)
            at=int.from_bytes(b[10:12],'little')
            if at>=2048:
                w['right_e1'].append([at,int.from_bytes(b[12:14],'little'),ms(int(t)-r[65]['pub'])])
        assert [x[:2] for x in w['right_e1']]==[[2048+192*k,192] for k in range(8)]
        if n==NAME and mode=='release':
            w['observed']=traced(d,lead,r)
            assert min(w['gain_vs_1288_ms'])>=0
            assert w['observed']['resume_ms']<w['right_e1'][0][2]<w['right_e1'][1][2]<w['queue'][0]['e1_end']
        if n==NAME:assert z['protected'] and z['latest']<=246
        z['target']=z['protected'] and not z['late'] and w['interval']==2 and min(w['gain_vs_1288_ms'])>=0 and z['fps']>out['1286']['fps'] and z['ack_gain_ms']>0
    return out

def main(dest):
    board=PREV/'budget1289'
    with patch.object(ref,'ROOT',ROOT):
        safety=ref.safety(NAME,preclaim='head8dwt',receiver=board,
                          program_hash=read(Path(__file__).resolve().parents[1]/'analysis/nes-window1289.json')['checks']['budget']['program_hash'])
    events=[x for x in records(ROOT/'latchedstop','cpu.csv') if x[0]=='67']
    request=next(i for i,x in enumerate(events) if x[4:]==['request1290','2240'])
    assert events[request-2][5].startswith('00020100') and events[request-1][4:]==['head','2']
    assert events[request+1][5].startswith('00020200')
    assert events[request+2][4]=='stop' and all(x[4] in ('stop','map') for x in events[request+2:])
    assert not any(x[4] in ('ppu','dma','consume') for x in events)
    delta=int(events[request+2][1])-int(events[request][1])
    duration=int(events[-1][1])-int(events[request+2][1])
    assert duration>=2*ref.old.PERIOD
    safety['map_stop_971']=dict(request_line=int(events[request][3]),sample_line=int(events[request+2][3]),
                                latency_clocks=delta,quiet_clocks=duration,no_dma=True,no_publish=True)
    data=dict(scope='CPI3 ARM with DWT and SPI driver, recorded ROM opportunities, Mesen 65816. 971 relative to 970 publish in ms. Positive gains are earlier. DMA fields VB, start/end line, bytes. Observed right DMA fields source, bytes, VB, start/end line.',
              guard=safety,cases={f'{m}-{s}-{l}':compare(m,s,l) for m in ('release','debug') for s in ('stage','title') for l in (24,6)})
    Path(dest).write_text(json.dumps(data,indent=1)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':main(sys.argv[1])
