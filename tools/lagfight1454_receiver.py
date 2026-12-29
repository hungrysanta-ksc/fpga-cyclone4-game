# SPDX-License-Identifier: MIT
"""Mesen LAG receiver: diagnostic stale scroll writes at the two battle transitions."""
import json
from hashlib import sha256
from struct import unpack,unpack_from
import sys
from unittest.mock import patch
import receiver_hit1453 as target
from lagfight1454 import ROOT
from prepare_cart1453 import ARM as OLD
from prepare_lag1447 import DEST


def verify(path,variant,program,feed,output,digest,inject,poses):
    acks=[]
    shown=[]
    for line in (path/'events.csv').read_text().splitlines():
        _,key,val=line.split(',')
        if key=='ack':
            acks.append(bytes.fromhex(val))
            assert acks[-1][0] in (0,1)
        elif key=='show':
            assert int(val)==len(shown)+1
            shown.append([])
        elif key.startswith('reg'):
            shown[-1].append((int(val)//256,int(key[-1]),int(val)%256))
    assert len(acks)==len(feed.splitlines())
    assert len(shown)==len(output)
    frames=[]
    for g,((page,scroll,oam),regs,nmi) in enumerate(zip(output,shown,poses,strict=True),1):
        def data(ext):
            return (path/f'{g}.{ext}').read_bytes()
        assert data('vram')==data('wram')==page,g
        if g>1:assert data('peer')==output[g-2][0]
        assert data('scroll')[:len(scroll)]==scroll
        assert data('oam')==oam
        expected=[]
        y=0
        entries=[]
        for i in range(0,len(scroll),5):
            if not scroll[i]:break
            entries.append([y,*unpack_from('<BHH',scroll,i)])
            if inject and y<inject:before=scroll[i+1:i+5]
            values=before if inject and y in (inject,inject+1) else scroll[i+1:i+5]
            expected.extend((y,offset//2,value) for offset,value in enumerate(values))
            y+=scroll[i]
        assert y==224
        assert regs==expected*2,(g,regs[:30],expected[:30])
        frames.append(dict(g=g,nmi=nmi,entries=entries,rgb_sha256=sha256(data('rgb')).hexdigest()))
    return dict(program=sha256(program).hexdigest(),packets=len(acks),digest=digest,
        hdma_write_bytes=sum(map(len,shown)),frames=frames)


def run(build,name):
    import replay_cart1446 as bench
    from lagfight1454 import COUNT
    with patch.object(bench,'OUT',ROOT):
        frames=[bench.frame(f'lag{i:02d}') for i in range(COUNT)]
    arm=OLD if build=='prior' else ROOT.parent/build
    path=ROOT/'receiver'/name
    path.mkdir(parents=True)
    poses=list(range(len(frames)))
    assert len({f[1] for f in frames})==1
    play=target.cpu.play
    def board(m,board,frames,unchanged,**kwargs):
        return play(m,0xc7,frames,unchanged,**kwargs)
    # The shared receiver packs a mixed-plane tile from its two actual
    # CHR addresses. Override only the source board in the caller.
    with patch.object(target.cpu,'play',board):
        feed,output,digest=target.stream(arm,'release',frames)
        assert target.stream(arm,'debug',frames)==(feed,output,digest)
    print(name,len(feed.splitlines()),digest,flush=True)
    original=target.lua
    def script(directory,where):
        src=original(directory,where)
        if where:
            src=src.replace('if y==132 or y==133 then',f'if y=={where} or y=={where+1} then')
            src=src.replace('assert(stale and (y==133 or lines==1))','assert(stale)')
            src=src.replace('elseif y==131 then',f'elseif y<{where} then')
            src=src.replace('assert(#replaced==8)','assert(#replaced==8 or #replaced==4)')
        return src
    with patch.object(target,'lua',script),patch.object(target.c,'PROGRAM',DEST/'sink-program.hex'),patch.object(target,'verify',verify):
        clean=target.invoke(path,build,feed,output,digest,0,poses)
        print('normal',clean['frames'][0]['entries'],flush=True)
        lut=unpack('<64H',target.cpu.video.palette())
        rgb=[bytes((c<<3)|(c>>2) for c in ((word>>shift)&31 for shift in (0,5,10))) for word in lut]
        for i,f in enumerate(frames,1):
            actual=(path/f'{i}.rgb').read_bytes()[7*768:231*768]
            wanted=b''.join(rgb[x] for x in f[2])
            assert actual==wanted,(i,sum(a!=b for a,b in zip(actual,wanted)))
        clean['wire_bytes']=sum(len(bytes.fromhex(line.split()[0].decode()))+3 for line in feed.splitlines())
        clean['pixels_checked']=len(frames)*256*224
        clean['feed_sha256']=sha256(feed).hexdigest()
        clean['debug_release_same_feed']=True
        clean['scope']='ARM E1 to Mesen SNES LAG MMIO. Independent substitutions after display ACK, no wall-clock inference.'
        for y in (132,34):
            out=path/f'stale{y}'
            target.invoke(out,build,feed,output,digest,y,poses)
            wrong=[]
            for i in range(1,len(frames)+1):
                a=(path/f'{i}.rgb').read_bytes()
                b=(out/f'{i}.rgb').read_bytes()
                assert len(a)==len(b)==256*239*3
                wrong.append(sum(a[k:k+3]!=b[k:k+3] for k in range(0,len(a),3)))
            print(y,'stale mismatch',wrong,flush=True)
            clean[f'stale_{y}_pixels']=wrong
            if build=='prior':assert min(wrong)>0
            else:assert not any(wrong)
    (path/'result.json').write_text(json.dumps(clean,indent=2)+'\n')


if __name__=='__main__':run(*sys.argv[1:])
