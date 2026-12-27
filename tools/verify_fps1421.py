# SPDX-License-Identifier: MIT
from unittest.mock import patch
import verify_fps1417 as v
import telemetry_fps1421 as telemetry
import verify_fps1420 as old
from capture_fps1421 import pixels as middle
from late_fps1420 import pixels
from stream_fps1417 import decode,run,stats
import check_fps1418 as checks
import handshake_fps1418 as handshake

from replay_fps1421 import OUT,ARM,BASE,RTL,root,scenes
from concurrent.futures import ProcessPoolExecutor
import sys,json

def check(key):
    with patch.multiple(checks,ARM=ARM,OUT=OUT):
        checks.check(key)

if __name__=='__main__' and sys.argv[1:]==['matrix']:
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(check,['debug','release','routes',*checks.prev.GAMES]))


def checkpixels(job):
    mode,start=job
    return dict((middle if start<3000 else pixels)(ARM,mode,start),mode=mode)

if __name__=='__main__' and sys.argv[1:]==['pixels']:
    with ProcessPoolExecutor(3) as pool:
        rows=list(pool.map(checkpixels,[(m,i) for m in ('debug','release') for i in (3458,3459,2315,2316)]))
    (OUT/'pixels.json').write_text(json.dumps(rows,indent=2))


def image(rows):
    # Resolve checked reuse against the actual previous display in each bank.
    banks=[None,None]
    for i,(tx,_) in enumerate(rows):
        obj=v.prev.oam(tx)
        pal=bytearray()
        rest=[]
        for q in tx:
            if q[0]!=225 or q[1]==7 or q[2]==4:continue
            if q[2]!=3:
                rest.append((q[1:3],q[11:-2]))
                continue
            assert q[1] in (2,4,5) and len(pal)==int.from_bytes(q[11:13],'little')
            payload=q[17:-2]
            n=len(payload) if q[1]==2 else int.from_bytes(q[15:17],'little')
            assert n%len(payload)==0
            pal+=payload*(n//len(payload))
        if len(obj)!=544:
            assert obj[1]==9 and not pal and all(banks)
            ident=int.from_bytes(obj[129:133],'little')
            assert ident==i-1 and banks[0]==banks[1]
            pal,tail=banks[i%2]
            obj=obj[17:129]+tail
        assert len(obj)==544 and len(pal)==512
        banks[i%2]=bytes(pal),obj[112:]
        yield decode(tx),sorted(rest),obj,bytes(pal)

fragmented=old.fragmented
def compare(scene):
    frames=fragmented() if scene=='fragmented' else scenes(scene)
    before=list(run(BASE,frames))
    result={}
    for mode in ('debug','release'):
        now=list(run(ARM,frames,mode=mode))
        for i,(a,b) in enumerate(zip(image(before),image(now),strict=True)):
            assert a==b,(scene,i,[j for j in range(4) if a[j]!=b[j]])
            assert all(1<=q[3]<=16 for q in now[i][0] if q[0]==233)
        v.visible(scene,now,(2987,3) if scene=='ten' else None)
        if mode=='debug':first=now
        else:assert [a for a,_ in first]==[b for b,_ in now]
    for key,rows in (('fixed',before),('steady',now)):
        r=[stats(*c) for c in rows[2:]]
        result[key]={f:sum(x[f] for x in r) for f in ('wire','tiles','packets','bulk','map_bytes','e0','e8')}
        result[key]['frames']=len(r)
    print('PASS',scene,result,flush=True)
    return scene,result

def verify():
    result={}
    with patch.object(v,'profile',root),patch.object(v.prev,'RTL',RTL):
        for test in ('pins','pixels','guards','resume','receipts'):
            k,r=v.other((test,ARM.name))
            print('PASS',k,flush=True)
            result[k]=r
    with patch.multiple(old,ARM=ARM,scenes=scenes):
        result['invalid_bank']=old.guard()
        result['aliases']=old.aliases()
    a,b=[handshake.check(ARM,m) for m in ('debug','release')]
    assert a==b
    result['handshake']=a
    result['probes']=telemetry.test(ARM)
    with ProcessPoolExecutor(3) as pool:
        result['streams']=dict(pool.map(compare,('closed','walk','late','ten','even','odd','entry','wipe','eight','fragmented','mid','mid2')))
    (OUT/'evidence.json').write_text(json.dumps(result,indent=2))

if __name__=='__main__' and not sys.argv[1:]:
    verify()
