# SPDX-License-Identifier: MIT
"""Separate ARM receipt timing from Mesen SNES queue service."""
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
import sys,json
import verify_fps1416 as prev
from stream_fps1417 import profile,series,old_stream,layout,run,stats,OUT,RTL,TREE,frame,pins

def scenes(scene):
    if scene=='wipe':return series()
    if scene=='entry':return series(668,3,7)
    if scene=='eight':return series(2990,3,8)
    return old_stream(scene)

def instrument(src):
    return prev.instrument(src).replace('if generation==2 then ready=', 'if generation>=2 then ready=').replace('generation~=2 or','not generation or generation<2 or')

def cpu(job):
    scene,k,delay=job
    key=f'{scene}-{k}-{delay}'
    root=profile(k)
    folder=OUT/'cpu'/key
    rows=prev.run(root,'debug',scenes(scene),layout(root,'debug'),folder,delay,
                  board=164,sink=RTL/TREE/'sink-program.hex',instrument=instrument)
    events=[s.split() for s in (folder/'events').read_text().splitlines()]
    result=[]
    for i in range(2,len(rows)):
        start,stop=rows[i-1]['final'],rows[i]['final']
        interval=[q for q in events if start<int(q[1])<=stop]
        seal=next(int(q[1]) for q in interval if q[0]=='head' and q[4]=='3')
        dma=[list(map(int,q[1:])) for q in interval if q[0]=='dma']
        result.append(dict(ack_ms=round((stop-start)/21477.27,4),vb=round((stop-start)/357366),
                        line=rows[i]['line'],dma=sum(b for t,_,_,b in dma),
                        residual=sum(b for t,_,_,b in dma if t>=seal),
                        seal_ms=round((stop-seal)/21477.27,4),clocks=rows[i]['clocks']))
    return key,result

def oam(tx):
    # A reused tail carries 112 bytes and its 4-byte ACK identity.
    # The packet sequence and CRC change with tile fragmentation.
    value=prev.oam(tx)
    return value if len(value)==544 else value[17:-2]

def visible(scene,rows,source=None):
    if source is None:
        if scene not in ('entry','wipe','eight'):return
        source={'entry':(668,3),'wipe':(2988,4),'eight':(2990,3)}[scene]
    start,stride=source
    banks=[({},bytearray(4096)) for _ in range(2)]
    for i,(tx,_) in enumerate(rows):
        tags,page=banks[i%2]
        tags.update(prev.decode(tx))
        for q in tx:
            if q[0]!=225 or q[2]!=2:continue
            off=int.from_bytes(q[11:13],'little')
            size=len(q)-19 if q[1]==2 else int.from_bytes(q[15:17],'little')
            data=q[17:-2]
            assert q[1] in (2,4,5) and size%len(data)==0
            page[off:off+size]=data*(size//len(data))
        if i<2:continue
        seal,=[q[17:-2] for q in tx if q[:2]==bytes([225,3])]
        assert seal[12:16]==bytes([0,0,255,3])
        source=frame(start+stride*(i-2))[0]
        for cell in range(28*32):
            v=int.from_bytes(page[2*cell:2*cell+2],'little')
            tag=source[cell+cell//32]
            assert v>>10==8+(tag>>14) and tags[0,v&1023][1]==(tag&16383,)*16,(scene,i,cell,v,tag)

def trace(job):
    scene,k=job
    seq=scenes(scene)
    before=list(run(profile('credit'),seq))
    after=list(run(profile(k),seq))
    for (a,_),(b,_) in zip(before,after):
        assert prev.decode(a)==prev.decode(b)
        assert oam(a)==oam(b)
        assert all(1<=q[3]<=16 for q in b if q[0]==233)
    if k in ("steady","page","short"):visible(scene,after)
    return scene+'-'+k,[stats(*row) for row in after][2:]

def other(job):
    f,k=job
    if f=='pins':
        import capture_fps1417 as cap
        v=prev.prev
        with patch.object(v,'BOARD',OUT),patch.object(v,'CAP',cap.CAP),patch.object(v,'state',cap.state),patch.object(v,'ARM',profile(k)),patch.object(v,'owners',lambda current:{n+1:[] for n in (668,2990,2998)}):
            return 'pins-'+k,{str(n):v.picture(n,True) for n in (668,2990,2998)}
    with patch.object(prev,'profile',profile):
        return getattr(prev,f)(k)

if __name__=='__main__':
    op,*ks=sys.argv[1:]
    for n in (668,2990,2998):assert frame(n)==pins(n)
    with ProcessPoolExecutor(3) as pool:
        for k in ks:
            tests=['entry','wipe','eight','walk','late']
            if op=='cpu': jobs=pool.map(cpu,[(s,k,d) for s in tests for d in (5000,9000,13000,17000)])
            elif op=='trace':jobs=pool.map(trace,[(s,k) for s in tests])
            else:jobs=pool.map(other,[(f,k) for f in op.split(',')])
            data=dict(jobs)
            (OUT/(op+'-'+k+'.json')).write_text(json.dumps(data,indent=2))
            print('PASS',op,k,flush=True)
