# SPDX-License-Identifier: MIT
"""1289. Compare 971 DMA spans using the same PPU, clocks and ownership checks."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

import report_nes_joint1287 as ref
from report_nes_joint1288 import receipts,ROOT as PRIOR
from report_nes_joint1287 import records,stats,read,ms,digest
from receiver_nes_joint1289 import ROOT,OLD,GATE,patch_body,encode,decode

LINK=Path('front/row/literal/paced/merge/B03')
FINAL=('quick','budget')
CONTROL=('first','warm','raw','drain','gap','split','pair','twin')

def stm(name,mode):
    return ROOT/name/LINK/mode/'link/src/obj-nes-100/firmware.stm'

def verify(name):
    src=OLD/GATE
    board=ROOT/(name+'1289')
    b=patch_body(bytearray((src/'body.bin').read_bytes()),name=='budget')
    assert b==(board/'body.bin').read_bytes()
    body=encode(b,0,2,short_pairs=True)
    rom=bytes.fromhex((board/'sink-program.hex').read_text())
    assert len(rom)==7168 and body in rom and decode(body,0,len(b),2,short_pairs=True)==b
    assert rom[5056:]==bytes.fromhex((src/'sink-program.hex').read_text())[5056:]
    with patch.object(ref,'ROOT',ROOT):
        safe=ref.safety(name,preclaim='head8dwt',receiver=board,program_hash=digest(board/'sink-program.hex'))
    safe['rom_free']=read(board/'build.json')['physical_free_B']
    assert safe['rom_free']>=0
    return safe

def frame(d,times,w):
    z=[(int(t),int(v)-times[65]['vb'],int(y),k,a) for g,t,v,y,k,a in records(d,'cpu.csv') if g=='67']
    pos=[i for i,e in enumerate(z) if e[3]=='dma']
    oam=next(i for i,e in enumerate(z) if e[3:]==('head','9'))
    retired=next(e for e in z[oam:] if e[3]=='ack')
    assert retired[4].startswith('0009')
    palette,last=pos[-2:]
    assert [int(z[i][4]) for i in (palette,last)]==[34*65536+2,4*65536+112]
    assert z[palette][1]==z[last][1]==w['interval']
    packets=[(ms(int(t)-times[65]['pub']),bytes.fromhex(b)) for g,t,o,b in records(d,'responses.csv')
             if g=='67' and o=='225' and b.startswith('0202')]
    w['left_map']=[(t,int.from_bytes(b[10:12],'little'),int.from_bytes(b[12:14],'little')) for t,b in packets if b[11]<8]
    assert [x[1:] for x in w['left_map']]==[(512,128),(896,128),(1600,64)]
    w['op9_ms']=ms(retired[0]-z[oam][0])
    w['color_pair_clocks']=z[last+1][0]-z[palette][0]
    w['before_color_clocks']=z[palette][0]-z[pos[-3]+1][0]
    w['queue']=receipts(d,times)
    assert [x['consume'] for x in w['queue']]==w['returns']
    w['dma_vb2']=sum(x[-1] for x in w['dma'] if x[0]==2)
    w['after_vb2']=sum(x[-1] for x in w['dma'] if x[0]>2)
    assert w['first_vb_bytes']+w['dma_vb2']+w['after_vb2']==times[66]['dma']

def compare(mode,scene,lead):
    stage=scene=='stage'
    tag=f'{mode}-{scene}dwt-{lead}'
    dirs={'1286':ref.BASE/('yieldmap-'+tag),'1288':PRIOR/('oam-'+tag)}
    if mode=='release':
        for n in (CONTROL if stage else ('twin',)):dirs[n]=ROOT/(n+'-'+tag)
    dirs.update({n:ROOT/(n+'-'+tag) for n in FINAL})
    base,rows=stats(dirs['1286'])
    out={}
    for n,d in dirs.items():
        z=ref.inspect(d,stage,base,rows)
        times=stats(d)[1]
        z['interval_changes']={str(times[i]['frame']):delta for i in range(3 if stage else 1,len(rows))
            if (delta:=times[i]['vb']-times[i-1]['vb']-rows[i]['vb']+rows[i-1]['vb'])}
        if stage:
            w=z['timeline']
            frame(d,times,w)
            z['protect_intervals']=[z['intervals'][str(f)] for f in (921,947,948,970)]
            del z['intervals']
            if n not in ('1286','1288'):
                z['flash_free']=212992-stm(n,mode).stat().st_size
                z['target']=bool(z['protected'] and w['interval']==2 and not z['late'] and
                        z['ack_gain_ms']>0 and z['fps']>out['1286']['fps'] and z['flash_free']>=0)
                if n in FINAL and mode=='release':
                    assert w['dma'][0][0]==1 and w['dma'][0][-1]==128
                    assert w['left_map'][0][0]<w['queue'][0]['e1_end']
        out[n]=z
    return out

if __name__=='__main__':
    for a,b in (('quick','split'),('twin','pair'),('quick','budget')):
        x,y=(stm(n,'release').read_bytes() for n in (a,b))
        assert x[:4]+x[8:]==y[:4]+y[8:]
    data=dict(scope='ARM CPI3 DWT with SPI driver, recorded ROM opportunities, Mesen 65816. Times in ms from 970 publish. Color pair clocks run from CGRAM launch through OAM completion. Controls include over-budget links.',
              checks={n:verify(n) for n in FINAL},
              cases={f'{m}-{s}-{l}':compare(m,s,l) for m in ('release','debug') for s in ('stage','title') for l in (24,6)})
    Path(sys.argv[1]).write_text(json.dumps(data,indent=1)+'\n',encoding='utf-8',newline='\n')
