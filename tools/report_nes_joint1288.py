# SPDX-License-Identifier: MIT
"""1288. Relate every 971 E8 sample to its E1 completion and actual 65816 consume."""
import json
from pathlib import Path
import sys
from unittest.mock import patch
import report_nes_joint1287 as ref
from report_nes_joint1287 import inspect, records, ms, stats, digest, read, PREV, GATE
from receiver_nes_joint1288 import ROOT, LIMIT, SAFE
from receiver_nes_joint1285 import fixed_encoder

PAIRS={'oam':PREV/GATE,'tail':ROOT/LIMIT,'beam':ROOT/SAFE}
CONTROLS=('row','twice','fifo','left','compact','lead','project','ahead','span','rescue','bound')


def receipts(folder,rows):
    t0=rows[65]['pub']
    cpu=[(int(t),k,a) for g,t,_,_,k,a in records(folder,'cpu.csv') if g=='67']
    heads=[t for t,k,a in cpu if k=='head' and a=='7']
    returns=[(t,int(a)) for t,k,a in cpu if k=='consume']
    status={}
    packets=[]
    for g,t,op,b in records(folder,'responses.csv'):
        if g!='67' or op=='208':continue
        p=bytes.fromhex(b)
        if op=='232' and p[6]:
            token=int.from_bytes(p[14:18],'little')
            status.setdefault(token,(int(t),p[6:18]))
        if op=='225' and p[0]==7:packets.append((int(t),p))
    assert len(packets)==len(heads)==len(returns)==len(status)
    result=[]
    for (accepted,p),head,(retired,token) in zip(packets,heads,returns,strict=True):
        seen,d=status[token]
        assert d[1]==p[1] and d[2:4]==p[14:16] and d[4:6]==p[10:12] and d[6:8]==p[8:10]
        assert seen<accepted<=head<retired
        result.append(dict(token=token,kind=p[1],size=int.from_bytes(p[14:16],'little'),
            e8=ms(seen-t0),e1_end=ms(accepted-t0),head=ms(head-t0),consume=ms(retired-t0)))
    return result


def checks(name,board):
    expected=None
    if board!=PREV/GATE:
        original=PREV/GATE
        body=bytearray((original/'body.bin').read_bytes())
        body[0xc49:0xc4b]=bytes.fromhex('40 09')
        if name=='beam':body[0xde0]=236
        assert body==(board/'body.bin').read_bytes()
        rom=bytes.fromhex((board/'sink-program.hex').read_text())
        base=bytes.fromhex((original/'sink-program.hex').read_text())
        assert len(rom)==len(base)==7168
        assert sum(a!=b for a,b in zip(rom,base))==(3 if name=='beam' else 2)
        assert fixed_encoder(body,0,2,short_pairs=True) in rom
        expected=digest(board/'sink-program.hex')
    queued='queued24dwt' if name=='beam' else 'queueddwt'
    with patch.object(ref,'ROOT',ROOT):
        safety=ref.safety(name,preclaim='earlydwt',receiver=board,program_hash=expected,queued=queued)
    safety['queued_stop']['lead']=24 if name=='beam' else 6
    if name=='beam':
        for mode in ('debug','release'):
            # Separately linked STM images, excluding the four build header bytes.
            path=Path('front/row/literal/paced/merge/B03')/mode/'link/src/obj-nes-100/firmware.stm'
            a,b=((ROOT/n/path).read_bytes() for n in ('oam','beam'))
            assert a[:4]==b[:4] and a[8:]==b[8:]
    return safety


def compare(mode,scene,lead):
    tag=f'{mode}-{scene}dwt-{lead}'
    stage=scene=='stage'
    dirs={'1286':ref.BASE/('yieldmap-'+tag),'1287':ref.ROOT/('prefix-'+tag)}
    if stage and mode=='release':
        dirs.update({k:ROOT/(k+'-'+tag) for k in CONTROLS})
    dirs.update({k:ROOT/(k+'-'+tag) for k in PAIRS})
    base,rows=stats(dirs['1286'])
    out={}
    for k,d in dirs.items():
        z=inspect(d,stage,base,rows)
        times=stats(d)[1]
        z['interval_changes']={str(times[i]['frame']):delta for i in range(3 if stage else 1,len(rows))
            if (delta:=times[i]['vb']-times[i-1]['vb']-rows[i]['vb']+rows[i-1]['vb'])}
        if stage:
            w=z['timeline']
            w['queue']=receipts(d,times)
            assert [p['consume'] for p in w['queue']]==w['returns']
            w['dma_vb2']=sum(x[-1] for x in w['dma'] if x[0]==2)
            w['after_vb2']=sum(x[-1] for x in w['dma'] if x[0]>2)
            assert w['first_vb_bytes']+w['dma_vb2']+w['after_vb2']==times[66]['dma']
            z['target']=z['protected'] and w['interval']==2 and not z['late'] and z['ack_gain_ms']>0 and z['fps']>out['1286']['fps']
        if k in CONTROLS:
            w=z['timeline']
            z={x:z[x] for x in ('vblanks','latest','ack_gain_ms','protected','target')}
            z.update({x:w[x] for x in ('request','last_grant','returns','first_vb_bytes','seal','interval','after_vb2')})
        out[k]=z
    return out

if __name__=='__main__':
    data=dict(scope='Linked ARM 3 CPI with DWT + SPI driver, recorded ROM grant calendar, Mesen 65816. Independent stage and title. 971 ms relative to 970 publish. E8 times are first observations, not producer completion.',
              checks={n:checks(n,b) for n,b in PAIRS.items()},
              cases={f'{m}-{s}-{l}':compare(m,s,l) for m in ('release','debug') for s in ('stage','title') for l in (24,6)})
    for tag,z in data['cases'].items():
        for n in ('1286',*PAIRS):
            v=z[n]
            print(tag,n,v['vblanks'],v['fps'],v['ack_gain_ms'],v['latest'],v.get('target'))
    Path(sys.argv[1]).write_text(json.dumps(data,indent=1)+'\n',encoding='utf-8',newline='\n')
