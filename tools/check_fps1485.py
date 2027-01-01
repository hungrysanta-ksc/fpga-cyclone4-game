# SPDX-License-Identifier: MIT
"""Check linked M4 output using OAM workload and separate full FPGA pin frames."""
from arm_fps1485 import OUT,PRIOR,patch
from check_fps1480 import frames as pins,q,run,fold
from objects_fps1476 import make,BASE
from check_fps1482 import replay,packet,blocks
from nes_library1458 import save,rom
from check_surom1085 import state
import sys,json
from hashlib import sha256

def make_frames():
    with patch.multiple(q,OUT=BASE/'idle803',N=1):
        template,pattern,_=q.poses()[0]
    blank=next(i for i in range(512) if not any(pattern[i*16:i*16+16]))
    rows=[list(map(int,s.split())) for s in (OUT/'attackProbe/resume.trace').read_text().splitlines()][2:3608]
    assert len(rows)==3606
    # PPU state at EndFrame plus estimated CHR banks sampled mid-screen.
    # Exercise the allocator against independent colors, with no BG load.
    return [make(r,template,pattern,blank) for r in rows[3006:3606:3]]

def compare(mode,edition,frames,chip):
    root=(OUT if edition==1485 else PRIOR)/'fixed'
    with patch.object(q.b,'fold',fold):
        result,tx,thumb=run(root,mode,frames,chip)
    counts=[sum(p[:3]==bytes([225,7,1]) for p in row) for row in tx]
    obj=[t['obj_tiles'] for t in result['tiles']]
    assert all(len(f[2])==57344 for f in frames)
    return dict(frames=len(frames),pixels=result['pixels_sha256'],obj=sum(obj),
        bulk=sum(counts),thumb=thumb,wire=sum(len(p) for row in tx for p in row),
        heavy=sum(v>10 for v in counts),maximum=max(counts))

def combat(edition,mode):
    frames=make_frames()
    result=[]
    for i in range(0,200,50):
        row=compare(mode,edition,frames[i:i+50],162)
        print(i,edition,mode,row,flush=True)
        result.append(row)
    (OUT/f'combat-{edition}-{mode}.json').write_text(json.dumps(result))

def scenes():
    data={}
    for key,chip in [('attack',162),('boat',162),('pressure',162),('next',162),('mn4',152),('m36',124)]:
        f=pins(key)
        a=compare('release',1484,f,chip)
        b=compare('release',1485,f,chip)
        c=compare('debug',1485,f,chip)
        assert a['pixels']==b['pixels']==c['pixels'] and dict(b,thumb=0)==dict(c,thumb=0)
        print(key,a,b,flush=True)
        data[key]=[a,b,c]
    game=save(0x1f590c8c,3,1).read_bytes()[36:]
    cart=rom(0x1f590c8c).read_bytes()
    for m in ('release','debug'):
        assert state(162,0x1f590c8c,len(cart)-16,len(game),root=OUT/'fixed',mode=m,has_battery=bool(cart[6]&2),
                     gameplay=game,header_battery=bool(cart[6]&2),check_lengths=True)==game
    (OUT/'scenes.json').write_text(json.dumps(data))

def client_check(start):
    import client_fps1476 as client
    frames=make_frames()[start:start+50]
    data=[]
    for base in (PRIOR,OUT):
        # Keep generated probes under this edition, even for the old binary.
        with patch.multiple(client,OUT=OUT,sample=lambda k:(frames,None),fold=fold):
            key='blast'+base.name[-4:]+('-'+str(start) if start!=100 else '')
            trial='fixed'
            original=q.c.Trial
            with patch.object(q.c,'Trial',lambda root,mode,layout:original(base/'fixed',mode,q.c.layout(base/'fixed',mode))):
                rows=client.check(key,trial)
        events=(OUT/f'client-{key}-{trial}/events.csv').read_text().splitlines()
        sizes=[int(r.split(',')[2])%65536 for r in events if ',dma,' in r]
        data.append(dict(rgb=[r['rgb'] for r in rows],dma=len(sizes),total=sum(sizes),
            lines=[r['scanline'] for r in rows],begin_ack=sum(r['begin_ack'] for r in rows),
            seal_ack=sum(r['seal_ack'] for r in rows)))
    assert data[0]['rgb']==data[1]['rgb']
    (OUT/(f'client-{start}.json' if start!=100 else 'client.json')).write_text(json.dumps(data))

def cross():
    ids=json.loads((OUT/'fixed/selectors.json').read_bytes())
    result={}
    f=make_frames()[170:188:3]
    for i,k in ids.items():
        encoder=packet if k in ['v4c','jbr','m5a','x5u','m12'] else blocks
        r=replay(OUT/'fixed','release',f,int(i),encoder)
        result[i]=r['pixels_sha256']
        print(i,k,result[i],flush=True)
    assert len(set(result.values()))==1
    (OUT/'fixed/cross.json').write_text(json.dumps(result))

if __name__=='__main__':
    if sys.argv[1]=='capture':
        import play_fps1476 as p
        with patch.object(p,'OUT',OUT):p.capture(3,'attackProbe',60)
    elif sys.argv[1]=='scenes':scenes()
    elif sys.argv[1]=='client':
        for i in map(int,sys.argv[2:] or range(0,200,50)):client_check(i)
    elif sys.argv[1]=='transition':
        import check_fps1483 as prev
        with patch.object(prev,'OUT',OUT):prev.check()
    elif sys.argv[1]=='cross':cross()
    else:combat(int(sys.argv[1]),sys.argv[2])
