# SPDX-License-Identifier: MIT
"""Real slot four inputs, pixel equivalence and paired 65816 playback."""
import check_fps1489 as old
from check_fps1489 import trace,q,fold,unpack,CPU
from arm_fps1491 import OUT,PRIOR,patch,copyfile
from scene_fps1490 import scenes as stage,cases
import check_fps1479 as chk
def scenes(k):
    if k!='lift':return stage(k)
    with patch.object(chk,'OUT',OUT):return chk.frames_for('mn4','active')

from check_fps1486 import state,save,rom
import phases_fps1489 as ph
import client_fps1476 as c
import json,sys
from hashlib import sha256

chips={'v47':162,'mn4':152,'m36':124}
def restore():
    result={}
    for k,id in chips.items():
        crc=0x1f590c8c if k=='v47' else cases[k][0]
        path=save(crc,4,1)
        saved=path.read_bytes()[36:]
        data=rom(crc).read_bytes()
        for m in ('debug','release'):
            assert state(id,crc,len(data)-16,len(saved),root=OUT/'fixed',mode=m,has_battery=(id==124),
                         gameplay=saved,header_battery=False,check_lengths=True)==saved
        print('restore',k,hex(crc),len(saved),flush=True)
        result[k]=dict(crc=f'{crc:08x}',slot=4,generation=1,payload=len(saved),sha256=sha256(path.read_bytes()).hexdigest())
    (OUT/'restore.json').write_text(json.dumps(result,indent=2))

def compare(k,trial):
    f=scenes(k)
    assert len(f)==(8 if k=='lift' else 14 if k=='v47' else 12)
    result=[]
    for root,mode in [(PRIOR/'fixed','release'),(OUT/trial,'release'),(OUT/trial,'debug')]:
        if trial!='fixed' and mode=='debug':break
        d,tx=trace(root,mode,f,chips.get(k,152))
        maps=[sum(int.from_bytes(a[13:15] if a[1]==2 else a[15:17],'little') for a in row if a[0]==225 and a[2]==2 and a[1] in (2,4,5)) for row in tx]
        d.update(warm_map=sum(maps[2:]),maps=maps,warm_wire=sum(len(a) for row in tx[2:] for a in row))
        print(k,root.parent.name,mode,d['warm_map'],d['warm_wire'],d['thumb'],maps,flush=True)
        if result:assert result[0]['pixels']==d['pixels']
        if mode=='debug':assert tx==previous
        previous=tx
        result.append(d)
    (OUT/(trial+'-'+k+'.json')).write_text(json.dumps(result,indent=2))

def sampled(k):
    # Use each phase, always resetting the two destination banks.
    # These are sub-sequences of the same capture, not a real-time clock.
    f=scenes(k)
    results=[]
    for step in (2,3):
        for first in range(step):
            batch=f[first::step]
            pairs=[]
            for root in (PRIOR,OUT):
                d,tx=trace(root/'fixed','release',batch,chips.get(k,152))
                assert all(a[1]!=10 for row in tx for a in row if a[0]==225)
                total=sum(int.from_bytes(a[13:15] if a[1]==2 else a[15:17],'little') for row in tx[2:] for a in row
                          if a[0]==225 and a[2]==2 and a[1] in (2,4,5))
                pairs.append(dict(n=len(batch)-2,map=total,wire=sum(len(a) for row in tx[2:] for a in row),pixels=d['pixels']))
            assert pairs[0]['pixels']==pairs[1]['pixels']
            print('sample',k,step,first,pairs[0]['map'],pairs[1]['map'],flush=True)
            results.append(dict(step=step,first=first,pair=pairs))
    (OUT/('stride-'+k+'.json')).write_text(json.dumps(results,indent=2))

def guards():
    import schedule_fps1489 as ack
    f=scenes('mn4')[:5]
    with patch.multiple(ack,OUT=OUT,frames=lambda label:f),patch.object(q.c,'unpack_raw_rows',unpack):
        rejected=ack.guards()
    assert len(rejected)==4
    (OUT/'guards.json').write_text(json.dumps(rejected))

def profiles():
    from arm_fps1486 import WIDE
    ids=json.loads((OUT/'fixed/selectors.json').read_bytes())
    f=scenes('mn4')[:5]
    result={}
    for n in sorted(WIDE):
        d,tx=trace(OUT/'fixed','release',f,n)
        result[n]=dict(board=ids[str(n)],pixels=d['pixels'],wire=d['wire'])
        print(n,result[n],flush=True)
    assert len(set(a['pixels'] for a in result.values()))==1
    (OUT/'profiles.json').write_text(json.dumps(result,indent=2))

def client(k):
    dst=OUT/'cpu'/k/'active/v47'
    dst.mkdir(exist_ok=True,parents=True)
    copyfile(CPU/("mn4" if k=="lift" else k)/'release/client/sink-program.hex',dst/'sink-program.hex')
    f=scenes(k)
    pair=[]
    for root in (PRIOR,OUT):
        name=k+root.name[-4:]
        copyfile((CPU if root==PRIOR else OUT)/("mn4" if k=="lift" else k)/'release/client/sink-program.hex',dst/'sink-program.hex')
        base,play=q.c.Trial,q.c.play
        with patch.multiple(c,BASE=dst.parents[1],OUT=OUT,sample=lambda key:(f,None),fold=fold),patch.multiple(q.c,
                Trial=lambda ignored,m,l:base(root/'fixed',m,q.c.layout(root/'fixed',m)),
                play=lambda runner,ignored,*a,**kw:play(runner,chips.get(k,152),*a,**kw),unpack_raw_rows=unpack):
            rows=c.check(name,'fixed')
        if pair:assert [x['rgb'] for x in prior]==[x['rgb'] for x in rows]
        prior=rows
        lines=(OUT/('client-'+name+'-fixed')/'events.csv').read_text().splitlines()
        sizes=[int(l.split(',')[2])%65536 for l in lines if ',dma,' in l]
        pair.append(dict(frames=len(f),dma=len(sizes),dma_bytes=sum(sizes),post_seal_bytes=sum(sum(x['dma']) for x in rows),
            begin_ack=sum(x['begin_ack'] for x in rows),seal_ack=sum(x['seal_ack'] for x in rows),latest=max(x['scanline'] for x in rows)))
    with patch.object(ph,'OUT',OUT):
        samples=[ph.run(k,v,len(f)) for v in (1490,1491)]
    assert all(abs(a[0]-b[0])<=1 for a,b in zip(*samples))
    for d,rows in zip(pair,samples):
        d['staggered']=dict(n=len(rows),begin_show=sum(x[1] for x in rows),seal_show=sum(x[2] for x in rows),
                first_dma=sum(x[3] for x in rows),remaining=sum(x[4] for x in rows),
                missed=sum(x[1]>(262-x[0])*1364 for x in rows))
    (OUT/('client-'+k+'.json')).write_text(json.dumps(pair,indent=2))
if __name__=='__main__':
    for test in sys.argv[1:]:
        if test=='restore':restore()
        elif test=='debug':
            with patch.object(old.b,'save',lambda crc,slot,gen:save(crc,slot,6 if crc==0xdbb3bc30 else gen)),patch.multiple(old,OUT=OUT,PRIOR=PRIOR):
                old.tests('debug')
        elif test=='profiles':profiles()
        elif test=='guards':guards()
        elif test.startswith('stride-'):sampled(test[7:])
        elif test.startswith('lift-'):compare('lift',test[5:])
        elif test in chips or test=='lift':compare(test,'fixed')
        elif test.startswith('client-'):client(test[7:])
        else:
            with patch.multiple(old,OUT=OUT,PRIOR=PRIOR):old.tests(test)
