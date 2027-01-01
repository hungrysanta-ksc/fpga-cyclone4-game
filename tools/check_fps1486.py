# SPDX-License-Identifier: MIT
"""Compare complete decoded pixels and run actual packed CPU clients."""
import check_fps1485 as prev
from check_fps1485 import q,fold,pins,run,save,rom,state
from arm_fps1486 import OUT,PRIOR
from unittest.mock import patch
import client_fps1476 as client
from pathlib import Path
from copy import deepcopy
import json,sys

original=q.c.unpack_raw_rows
def unpack(parts,scroll):
    n=len(parts[7])//256
    if 3<=n<=7 and len(scroll)==1370+256*n:
        raw=scroll[1121:-249]
        full=bytearray(2048)
        for off in range(0,len(raw),2):
            word=off//2
            pos=2*((word&127)*8+(word>>7))
            full[pos:pos+2]=raw[off:off+2]
        scroll=scroll[:1121]+full+scroll[-249:]
    return original(parts,scroll)

def directed():
    base=pins('boat')[5]
    out=[]
    for count in (3,4,3,4,7,6,5,7,5,7,2,1,3,6,1,2,7,7,7,7):
        p,pattern,pix=deepcopy(base)
        p=list(p)
        p[4]=list(p[4])
        p[7]=[]
        pix=bytearray(pix)
        extra=[y for y in range(1,9) if not p[4][y]>>49&1][:count-1]
        n=0
        for y in range(224):
            if p[4][y]>>49&1 or (y in extra):
                p[4][y]=(1<<49)|(n<<50)
                row=bytes((x*7+y+len(out)*11)%64 for x in range(256))
                p[7].extend(row)
                pix[256*y:256*(y+1)]=row
                n+=1
        assert n==count
        out.append((p,pattern,bytes(pix)))
    return out

def mixed():
    # Directed load only: 1485 slot 3 final attack OAM and synthetic wave
    # lines. Keep the background blank so priority is independently known.
    out=[]
    for i,(p,pattern,pix) in enumerate(prev.make_frames()[-24:]):
        p=deepcopy(p)
        p[7]=[]
        pix=bytearray(pix)
        for y in range(160,224):
            p[4][y]|=((i+y//4)%5)<<15
        for row in range((3,3,4,5,6,7,2,2)[i%8]):
            y=192+row
            p[4][y]=(1<<49)|(row<<50)
            raw=bytes([p[5][0]])*256 if not row else bytes((x+i+y)%64 for x in range(256))
            p[7].extend(raw)
            pix[256*y:256*(y+1)]=raw
        out.append((p,pattern,bytes(pix)))
    return out

def frames(key):
    if key=='mixed':return mixed()
    if key=='stress':return directed()
    if key=='wave':return pins('boat')+pins('attack')+pins('pressure')+pins('next')
    return pins(key)

def scenes():
    data={}
    for key,chip in [('attack',162),('boat',162),('pressure',162),('next',162),('mn4',152),('m36',124),('stress',162)]:
        f=frames(key)
        rows=[]
        for base,mode in ((PRIOR,'release'),(OUT,'release'),(OUT,'debug')):
            with patch.object(q.b,'fold',fold):
                r,tx,thumb=run(base/'fixed',mode,f,chip)
            row=dict(frames=len(f),pixels=r['pixels_sha256'],wire=sum(len(p) for r in tx for p in r),
                     thumb=thumb,counts=[next(p for p in r if p[0:2]==bytes([225,3]))[39] for r in tx])
            print(key,base.name,mode,row,flush=True)
            rows.append(row)
        assert len({r['pixels'] for r in rows})==1 and dict(rows[1],thumb=0)==dict(rows[2],thumb=0)
        data[key]=rows
    game=save(0x1f590c8c,3,1).read_bytes()[36:]
    cart=rom(0x1f590c8c).read_bytes()
    for m in ('release','debug'):
        assert state(162,0x1f590c8c,len(cart)-16,len(game),root=OUT/'fixed',mode=m,has_battery=bool(cart[6]&2),
                     gameplay=game,header_battery=bool(cart[6]&2),check_lengths=True)==game
    (OUT/'scenes.json').write_text(json.dumps(data))

def cpu(key,k):
    f=frames(key)
    pair=[]
    for base,folder in ((PRIOR,'prior'),(OUT,'client')):
        name=key+k+folder
        src=OUT/k/'release'/folder/'sink-program.hex'
        dst=OUT/'cpu'/name/'active/v47'
        dst.mkdir(parents=True,exist_ok=True)
        (dst/'sink-program.hex').write_bytes(src.read_bytes())
        trial=q.c.Trial
        play=q.c.play
        def mapped(runner,board,*a,**kw):
            return play(runner,dict(v47=162,mn4=152,m36=124)[k],*a,**kw)
        script=client.column.script
        def dump(*args):
            return script(*args).replace(" log:flush()", """ if key=='show' or (key=='head' and arg==3) then
  log:write(st.masterClock,',phase,',st.frameCount,'\\n')
 end
 log:flush()""").replace("  dump(gen..'.vram'", "  dump(gen..'.raw',emu.memType.snesVideoRam,0x5000+0x4000*bank,2048)\n  dump(gen..'.vram'")
        with patch.object(client.column,'script',dump),patch.multiple(client,OUT=OUT,BASE=dst.parents[1],sample=lambda key:(f,None),fold=fold),patch.multiple(q.c,
             Trial=lambda root,mode,layout:trial(base/'fixed',mode,q.c.layout(base/'fixed',mode)),play=mapped):
            rows=client.check(name,'fixed')
        path=OUT/f'client-{name}-fixed'
        seals=[bytes.fromhex(line.split()[0]) for line in (path/'feed.txt').read_text().splitlines() if line.startswith('03')]
        phases=[int(v) for t,ev,v in (line.split(',') for line in (path/'events.csv').read_text().splitlines()) if ev=='phase']
        assert len(phases)==2*len(seals)==2*len(rows)
        for i,(r,seal) in enumerate(zip(rows,seals),1):
            r['frames_elapsed']=phases[2*i-1]-phases[2*i-2]
            r['rows']=seal[38]
            r['wire_size']=int.from_bytes(seal[26:28],'little')
            if r['rows']:
                data=(path/f'{i}.raw').read_bytes()
                assert len(data)==2048
                if pair and pair[0][i-1]['rows']==r['rows']:
                    assert data==(OUT/f'client-{key}{k}prior-fixed/{i}.raw').read_bytes()
                for offset in range(0,2048,16):
                    assert not any(data[offset+r['rows']*2:offset+16]),(name,i,offset,r['rows'])
        pair.append(rows)
    (OUT/f'{key}-{k}.json').write_text(json.dumps(pair,indent=2))
    assert [a['rgb'] for a in pair[0]]==[a['rgb'] for a in pair[1]]

def formats():
    ids=json.loads((OUT/'fixed/selectors.json').read_bytes())
    result={}
    f=[]
    for p,pattern,pix in prev.make_frames()[:2]:
        n=3 if not f else 7
        p[2]=[]
        p[7]=[]
        pix=bytearray([p[5][0]])*57344
        for row in range(n):
            y=160+row
            p[4][y]=(1<<49)|(row<<50)
            raw=bytes((x+y)%64 for x in range(256))
            p[7].extend(raw)
            pix[256*y:256*(y+1)]=raw
        f.append((p,pattern,bytes(pix)))
    for i,k in ids.items():
        encoder=prev.packet if k in ['v4c','jbr','m5a','x5u','m12'] else prev.blocks
        with patch.object(q.b,'fold',fold),patch.object(q.c.video,'blocks',encoder):
            r,tx,_=run(OUT/'fixed','release',f,int(i))
        sizes=[next(int.from_bytes(p[27:29],'little') for p in row if p[:2]==bytes([225,3])) for row in tx]
        assert sizes==([2138,3162] if k in ('mn4','m36','v47') else [3418,3418]),(i,k,sizes)
        result[i]=[k,sizes,r['pixels_sha256']]
        print(i,k,sizes,flush=True)
    assert len({v[2] for v in result.values()})==1
    (OUT/'formats.json').write_text(json.dumps(result))

if __name__=='__main__':
    with patch.object(q.c,'unpack_raw_rows',unpack):
        if sys.argv[1]=='scenes':scenes()
        elif sys.argv[1]=='formats':formats()
        elif sys.argv[1]=='transition':
            import check_fps1483 as earlier
            with patch.object(earlier,'OUT',OUT):earlier.check()
        elif sys.argv[1]=='cross':
            attack=prev.make_frames()
            with patch.object(prev,"OUT",OUT):
                with patch.object(prev,'make_frames',lambda:attack):prev.cross()
        else:cpu(*sys.argv[1:])
