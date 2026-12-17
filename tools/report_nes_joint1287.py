# SPDX-License-Identifier: MIT
"""1287. Keep cold, stage, title, consumer ownership and control comparisons separate."""
import json
from pathlib import Path
import sys
from unittest.mock import patch
from stage_nes_joint1286 import ROOT as BASE, PREV
from stage_nes_joint1287 import ROOT
from report_nes_joint1286 import timeline
from receiver_nes_joint1285 import GATE
from report_nes_joint1276 import MASTER, stats, digest
from report_nes_joint1282 import records, read, audit, ms
import report_nes_joint1282 as old




def safety(name, *, preclaim=None, receiver=PREV/GATE, program_hash=None, queued="queueddwt", arm=None, held="held02"):
    with patch.object(old,'ROOT',ROOT):
        x=old.safety(name,held,preclaim or ('idle6dwt' if name=='joined' else 'head5dwt'),receiver.name)
    for mode in ('release','debug'):
        obj=(arm or ROOT/name)/'front/row/literal/paced/merge/B03'/mode/'link/src/obj-nes-100'
        assert digest(obj/'firmware.stm')==x['guard'][mode]['firmware']['firmware_sha256']
    q=read(ROOT/(name+queued)/'stop.json')
    assert q['queued'] and q['ack'].startswith('e409') and not q['published']
    x['queued_stop']=q
    for op in (2,5,9):
        for i in (0,1):
            v=x['stop'][f'op{op}-{i}']
            assert v['ack'].startswith(f'e4{op:02x}') and v['no_publish'] and v['prior_dma']==i
            events=list(records(ROOT/(name+held)/f'op{op}-{i}','cpu.csv'))
            stop=next(j for j,e in enumerate(events) if e[4]=='stop')
            head=max(j for j,e in enumerate(events[:stop]) if e[4]=='head')
            assert events[head][5]==str(op) and events[-1][5]==v['ack']
            assert sum(e[4]=='heldDMA' for e in events[head:stop])==i
            assert not any(e[4] in ('ppu','dma') for e in events[stop:])
    dup=list(records(ROOT/(name+'duplicate03'),'cpu.csv'))
    cut=next(i for i,e in enumerate(dup) if e[4:]==['duplicate','87'])
    assert dup[cut-1][4]=='run87'
    off,size=map(int,dup[cut-1][5].split('/'))
    assert off<=87*16<off+size and dup[-1][5].startswith('e007')
    assert not any(e[4] in ('consume','ppu','dma') for e in dup[cut:])
    x['duplicate_slot87']=[off,size,dup[-1][5]]
    x['program_hash']=digest(receiver/'sink-program.hex')
    if program_hash is None:
        program_hash=read(Path(__file__).resolve().parents[1]/'analysis/nes-window1285.json')['board']['program']
    assert x['program_hash']==program_hash
    return x


def inspect(d,stage,ref,reference):
    s,r=stats(d)
    for key in ('mode','lead','title','driver','rom_reads','ppu_hash'):
        assert ref[key]==s[key],(d,key)
    rom=list(records(d,'grants.csv'))
    assert len(rom)==s['rom_reads']
    for x,y in zip(r,reference,strict=True):
        for k in ('ppu','frame','columns','offset','changed'):
            assert x.get(k)==y.get(k),(d,k)
    a=r[2:] if stage else r
    z={k:s[k] for k in ('vblanks','last_ack','rom_reads','ppu_hash','wire_bytes','stream_hash')}
    z.update(fps=round(MASTER*(len(a)-1)/(a[-1]['pub']-a[0]['pub']),6),
             ack_gain_ms=ms(ref['last_ack']-s['last_ack']),latest=max(x['pub_line'] for x in r),
             late=[x['frame'] for x in r if x['pub_line']>246])
    z['ownership']=audit(d,r,'stage' if stage else 'title',require_dma=stage,extra=('2',))
    if stage:
        z['intervals']={str(i+905):r[i]['vb']-r[i-1]['vb'] for i in range(3,len(r))}
        z['protected']=all(z['intervals'][str(i)]==2 for i in (921,947,948,970))
        z['timeline']=w=timeline(d,r)[971]
        t=r[65]['pub']
        req=[(int(x),int(y)) for n,b,x,y in rom if n=='67']
        assert len(req)==104
        w.update(request=ms(req[0][0]-t),last_grant=ms(req[-1][1]-t),
                 first_vb_bytes=sum(row[3] for row in w['dma'] if row[0]==1))
        w['returns']=[ms(int(x)-t) for n,x,v,l,k,a in records(d,'cpu.csv') if n=='67' and k=='consume']
        assert max(w['returns'])<w['seal']<w['pub']<w['ack']
    return z

def compare(mode,scene,lead):
    stage=scene=='stage'
    tag=f'{mode}-{scene}dwt-{lead}'
    paths={'1286':BASE/f'yieldmap-{tag}'}
    if mode=='release' and stage:paths['front']=BASE/f'front-{tag}'
    for trial in ('window','joined','paired','prefix'):
        paths[trial]=ROOT/f'{trial}-{tag}'
    ref,rows=stats(paths['1286'])
    out={}
    for name,d in paths.items():
        z=out[name]=inspect(d,stage,ref,rows)
        z['both_faster']=z['fps']>out['1286']['fps'] and z['ack_gain_ms']>0
        if stage and 'front' in out:
            z['gain_vs_front_ms']=round(out['front']['timeline']['request']-z['timeline']['request'],4)
        print(tag,name,z['vblanks'],z['fps'],z['ack_gain_ms'],z['latest'],flush=True)
    return out

if __name__=='__main__':
    data=dict(scope='Mesen 65816, linked ARM DWT at 3 CPI, recorded ROM calendar. Separate scenes. Times in ms from previous publish. DMA = relative VB, first and last lines, bytes.',
              receiver=GATE,cases={f'{m}-{s}-{l}':compare(m,s,l) for m in ('release','debug') for s in ('stage','title') for l in (24,6)},
              guards={n:safety(n) for n in ('joined','prefix')})
    Path(sys.argv[1]).write_text(json.dumps(data,indent=1)+'\n',encoding='utf-8',newline='\n')
