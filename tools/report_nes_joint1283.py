# SPDX-License-Identifier: MIT
"""Verify paired 1280/1282/1283 schedules with unchanged input and display contents."""
from pathlib import Path
import json,sys
from unittest.mock import patch
from stage_nes_joint1283 import ROOT,TRIALS
import report_nes_joint1282 as old
from report_nes_joint1282 import ms,stats,records,audit,fit
from report_nes_joint1276 import MASTER

def detail(folder,rows,g):
    r,prev=rows[g-1],rows[g-2]
    def at(t):return ms(int(t)-prev['pub'])
    spi=[(int(t),int(k),bytes.fromhex(b)) for n,t,k,b in records(folder,'responses.csv')
         if n==str(g) and k in ('225','233')]
    sent=[(t,b) for t,k,b in spi if k==225]
    heads=[];acks=[];dma=[]
    for n,t,v,l,k,a in records(folder,'cpu.csv'):
        if n!=str(g):continue
        if k=='dma':dma.append((int(v),int(l),int(a)%65536))
        if k=='head':heads.append((int(t),int(a)))
        if k=='ack':acks.append(int(t))
    assert len(heads)==len(acks)==len(sent)
    for (t,b),(h,op),ack in zip(sent,heads,acks):
        assert op==b[0] and t<=h<ack
    assert heads[-1]==(r['seal'],3) and acks[-1]==r['ack']
    oam=[i for i,(_,b) in enumerate(sent) if b[0]==9]
    d=dict(interval=r['vb']-prev['vb'],ready_ms=at(prev['capture_ready']),
           begin_ms=at(sent[0][0]),requests_ms=[at(t) for t,k,b in spi if k==233],
           tile_returns_ms=[at(acks[i]) for i,(_,b) in enumerate(sent) if b[0]==7],
           seal_tx_ms=at(sent[-1][0]),seal_head_ms=at(r['seal']),line=r['pub_line'],
           pub_ms=at(r['pub']),ack_ms=at(r['ack']))
    d.update(previous_vb=prev['vb'],vb=r['vb'],ack_clock=r['ack'],dma=dma)
    if g==17 and (folder/'grants.csv').exists():
        block=[(int(t),int(u)) for n,i,t,u in records(folder,'grants.csv') if n=='17' and i=='2']
        assert len(block)==16 and all(t<u for t,u in block)
        d.update(second_batch_done_ms=at(block[-1][1]),max_request_to_response_ms=ms(max(u-t for t,u in block)))
    if oam:
        i=oam[-1]
        d.update(oam_ack_ms=at(acks[i]),queued_seal=sent[-1][0]<acks[i])
    return d

def compare(mode,scene,lead,checked):
    suffix=f'{mode}-{scene}dwt-{lead}'
    base=old.parent.ROOT/f'base-{mode}-{scene}dwt2-{lead}'
    baseline,ref=stats(base)
    stage=scene=='stage'
    paths={'base':base,'paced':old.ROOT/('paced+page02-'+suffix)}
    paths.update({t:ROOT/(t+'+page02-'+suffix) for t in (TRIALS if mode=='release' else checked)})
    results={}
    for name,d in paths.items():
        s,rows=stats(d)
        assert (s['mode'],s['lead'],s['title'])==(mode,lead,not stage)
        assert s['rom_reads']==baseline['rom_reads'] and s['driver']==baseline['driver']
        if name!='base':assert sum(1 for _ in records(d,'grants.csv'))==s['rom_reads']
        for i,(x,y) in enumerate(zip(rows,ref,strict=True)):
            for key in ('ppu','frame','columns','offset','changed'):
                assert x.get(key)==y.get(key),(name,suffix,i,key)
        window=rows[2:] if stage else rows
        z=results[name]={k:s[k] for k in ('vblanks','first_two_lines','late','max_line','last_ack','ppu_hash')}
        z.update(fps=round(MASTER*(len(window)-1)/(window[-1]['pub']-window[0]['pub']),5),
                 ack_gain_ms=ms(baseline['last_ack']-s['last_ack']))
        if name in ('base','paced','scan')+checked:
            z['misses']=s['misses']
            z['ownership']=audit(d,rows,'ownership',require_dma=stage)
            for g in ((17,44) if stage else (10,)):
                z[str(g+904 if stage else g)]=detail(d,rows,g)
            if stage and name=='base':z['947']=detail(d,rows,43)
            if stage and name!='base':
                z['947']=old.timeline(d,rows,lead)
        else:
            z['intervals']=[rows[i]['vb']-rows[i-1]['vb'] for i in ((16,42,43) if stage else (9,))]
        if stage:
            z['map_first']=any(g=='43' and k=='dma' and int(a)==24*65536+1536 and
                               int(v)==rows[41]['vb']+1 and int(t)<rows[42]['seal']
                               for g,t,v,l,k,a in records(d,'cpu.csv'))
    return results

def literals(mode):
    # Same linked packet entry, after the transport CRC. Compare every
    # partial map, directory/usage and token update, including rejected data.
    from run_nes_input_arm1192 import Receiver,RECEIVER
    from plan_cart1106 import fields,blocks
    from replay_nes_hybrid1275 import SAMPLES
    from stage_nes_hybrid1275 import OUT
    pair=[Receiver(ROOT/t/'paced/merge/B03'/mode/'link/src/obj-nes-100/sd2snes.elf')
          for t in ('room','literal')]
    addr=0x20024000
    for m in pair:m.uc.mem_write(m.symbols['nes_board_id'],bytes([0x95]))
    def feed(tok,data,accept):
        for m in pair:
            m.uc.mem_write(addr,bytes(data))
            ok=m.call('nes_native165_packet',[RECEIVER,tok,addr,len(data)])
            assert ok==accept,(tok,ok,accept,sample,data[:12].hex(),len(data))
        copies=[m.uc.mem_read(RECEIVER,0x3000) for m in pair]
        assert copies[0]==copies[1],(mode,tok)
    counts=[0,0]
    for sample in SAMPLES:
        packets=blocks(fields('smb3',OUT=OUT/'game02'/str(sample),edition=1275),generation=10)
        for m in pair:m.uc.mem_write(RECEIVER,bytes(0x3000))
        # COMMIT needs D3 and is exercised in the full paired runs.
        assert packets[-1][:2]==bytes([0xe0,3])
        for tok,data in enumerate(packets[:-1]):
            feed(tok,data,True)
            for j,m in enumerate(pair):counts[j]+=m.insns
            if tok==0:
                saved=bytes(pair[0].uc.mem_read(RECEIVER,0x3000))
                for pos in (0,1,2,3,120,123,len(packets[1])-5,len(packets[1])-3,None):
                    bad=bytearray(packets[1])
                    if pos is None:bad.pop()
                    else:bad[pos]^=1
                    feed(1,bad,False)
                    for m in pair:m.uc.mem_write(RECEIVER,saved)
    return dict(samples=len(SAMPLES),rejected=9*len(SAMPLES),instructions=counts)

def main(dest):
    checked=('room','literal')
    with patch.object(old,'ROOT',ROOT):
        guards={name:old.safety(name,'held02','idle02') for name in checked}
    for name in checked:
        q=old.read(ROOT/(name+'queued02')/'stop.json')
        assert q['queued'] and q['ack'].startswith('e409') and not q['published']
        guards[name]['queued_stop']=q
    with patch.object(fit,'ROOT',old.parent.ROOT):
        board=fit.timing('fit02','page02')
    cases={}
    for mode in ('release','debug'):
        for scene in ('stage','title'):
            for lead in (24,6):
                key=f'{mode}-{scene}-{lead}'
                cases[key]=compare(mode,scene,lead,checked)
                print(key,flush=True)
    def passes(key,name):
        case=cases[key]
        trial=case[name]
        if max(trial['first_two_lines'])>246 or trial['late'] or trial['ack_gain_ms']<=0:return False
        if trial['fps']<=case['base']['fps']:return False
        if 'stage' in key:
            gaps=trial['intervals'] if 'intervals' in trial else [trial[str(k)]['interval'] for k in (921,947,948)]
            return trial['map_first'] and gaps==[2,2,2]
        gap=trial['intervals'][0] if 'intervals' in trial else trial['10']['interval']
        return gap<case['base']['10']['interval']
    for name in checked:
        for lead in (24,6):
            z=cases[f'release-stage-{lead}'][name]
            t=z['947']
            assert t['pinned'] and t['grants_during_map_delivery']==16 and z['map_first']
            assert t['full_map_dma']['before_seal'] and t['interval']==2 and t['pub_line']<=246
            assert z['921']['interval']==z['948']['interval']==2
            assert z['948']['queued_seal'] and max(z[k]['line'] for k in ('921','948'))<=246
    accepted=[t for t in TRIALS if all(passes(k,t) for k in cases if k.startswith('release'))]
    result=dict(scope='DWT on, 3 CPI, recorded ROM calendar, separate Mesen title and stage runs',
                literal_parity={m:literals(m) for m in ('release','debug')},
                release_passes=accepted,checks=guards,prior_fit=board,cases=cases)
    dest.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':main(Path(sys.argv[1]))
