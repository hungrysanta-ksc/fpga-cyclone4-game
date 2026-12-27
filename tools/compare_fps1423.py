# SPDX-License-Identifier: MIT
"""Partition E9 batches, E8 polls, OAM spans and late palette timing."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
import json

from replay_fps1423 import ARM,BASE,OUT,stream,scenes,root
from scroll_fps1423 import check
from verify_fps1423 import image

def packets(frame):
    tx,calls=frame
    remaining=iter(tx)
    banks=[]
    run=[]
    e8=0
    oam=[]
    for code in calls:
        if code==232:
            e8+=1
            continue
        if code in (208,209,210,211,224):
            continue
        q=next(remaining)
        assert q[0]==code
        if code==233:
            run.append(q[3])
        if code==225 and q[1]==7:
            banks.append([int.from_bytes(q[15:17],'little'),e8])
            e8=0
        if code==225 and q[2]==4:
            oam.append([q[1],len(q)-19])
    assert next(remaining,None) is None
    st=stream.stats(tx,calls)
    assert run==st['groups'] and sum(r[1] for r in banks)+e8==st['e8']
    return dict(batches=run,distinct_slots=st['tiles'],returns_and_e8=banks,
                trailing_e8=e8,oam=oam,oam_wire=sum(size+19 for _,size in oam))

def early():
    seq=scenes('pair')
    ref=list(image(stream.run(BASE,seq)))
    result={}
    for k in ('tight','packed','prime','mix',ARM.name):
        frames=list(stream.run(root(k),seq))
        # Wire ordering can change, but every slot, palette, OBJ and HDMA
        # destination must agree after resolving the two bank histories.
        assert list(image(frames))==ref,k
        result[k]=list(map(packets,frames[2:]))
    assert result[ARM.name]==result['tight']
    return 'early',result

def late(scene):
    data={}
    for path in (BASE,ARM):
        rows=list(stream.run(path,scenes(scene)))
        lengths=Counter()
        for tx,_ in rows[2:]:
            lengths[tuple(len(q)-19 for q in tx if q[:3]==b'\xe1\x02\x03')]+=1
        data[path.name]=dict(palette={str(k):v for k,v in lengths.items()})
        if path==BASE:
            old=rows
        else:
            assert list(image(old))==list(image(rows))
            for (before,a),(after,b) in zip(old,rows,strict=True):
                assert a==b
                for x,y in zip(before,after,strict=True):
                    assert x==y or (x[:3]==y[:3]==b'\xe1\x02\x03' and x[3:11]==y[3:11])
        if scene=='odd':
            data[path.name]['peaks']={k:packets(rows[2+(k-3459)//2]) for k in (3487,3495)}
    return scene,data

def scroll(parity):
    data={}
    for arm,mode in ((BASE,'debug'),(ARM,'debug'),(ARM,'release')):
        row=check(arm,mode,parity)
        data[arm.name+'-'+mode]=row
    old=data[BASE.name+'-debug']
    new=data[ARM.name+'-debug']
    assert new==data[ARM.name+'-release'] and not new['mismatch']
    assert not new['rebased'] and new['rows']<=old['rows']
    if parity==0:assert old==new
    for v in data.values():v.pop('detail')
    return 'scroll'+str(parity),data

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        jobs=[pool.submit(early)]+[pool.submit(late,s) for s in ('odd','even')]
        jobs.extend(pool.submit(scroll,i) for i in (0,1))
        data={}
        for job in jobs:
            k,v=job.result()
            print('PASS',k,flush=True)
            data[k]=v
        (OUT/'compare.json').write_text(json.dumps(data,indent=2))
