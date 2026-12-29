# SPDX-License-Identifier: MIT
"""Check both ARM builds on the Mesen 65816 receiver and isolate a stale split.

The stale diagnostic replaces the payload, never the length, of HDMA
entries over six lines, of H alone through a whole pane, and of both
H and V until the end of the frame. It runs
after the ACK, separately from the unmodified receiver measurements.
"""
from hashlib import sha256
import json
from struct import unpack
import sys
from unittest.mock import patch

import receiver_hit1453 as target
import replay_cart1446 as bench
from lagfight1454_receiver import verify as normal
from lagfight1455 import ROOT, COUNT
from prepare_cart1454 import ARM as OLD
from prepare_lag1447 import DEST


def inject_table(scroll,start):
    start,limit,width=start
    result=bytearray(scroll)
    y=0
    for i in range(0,len(scroll),5):
        if not scroll[i]:break
        if y<start:before=scroll[i+1:i+5]
        elif y<limit:result[i+1:i+width+1]=before[:width]
        y+=scroll[i]
    assert y==224
    return bytes(result)


def verify(path,variant,program,feed,output,digest,inject,poses):
    if not inject:return normal(path,variant,program,feed,output,digest,inject,poses)
    # The ACK-time dump always precedes each injected table edit.
    regs=[]
    acks=[]
    for line in (path/'events.csv').read_text().splitlines():
        _,key,val=line.split(',')
        if key=='ack':
            acks.append(bytes.fromhex(val))
            assert acks[-1][0] in (0,1)
        elif key=='show':
            assert int(val)==len(regs)+1
            regs.append([])
        elif key.startswith('reg'):
            regs[-1].append((int(val)//256,int(key[-1]),int(val)%256))
    assert len(acks)==len(feed.splitlines())
    for g,((page,scroll,oam),actual) in enumerate(zip(output,regs,strict=True),1):
        def data(ext):return (path/f'{g}.{ext}').read_bytes()
        assert data('vram')==data('wram')==page
        assert data('scroll')[:len(scroll)]==scroll
        assert data('oam')==oam
        test=inject_table(scroll,inject)
        expected=[]
        y=0
        for i in range(0,len(test),5):
            if not test[i]:break
            expected.extend((y,k//2,v) for k,v in enumerate(test[i+1:i+5]))
            y+=test[i]
        assert actual==expected*2


def run(build,name):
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
    with patch.object(target.cpu,'play',board):
        feed,output,digest=target.stream(arm,'release',frames)
        assert target.stream(arm,'debug',frames)==(feed,output,digest)
    print(name,len(feed.splitlines()),digest,flush=True)
    original=target.lua
    def script(directory,where):
        src=original(directory,where)
        if where:
            where,limit,width=where
            src=src.replace('if y==132 or y==133 then',f'if y>={where} and y<{limit} then')
            src=src.replace('for k=1,4 do\n     replaced',f'for k=1,{width} do\n     replaced')
            src=src.replace('assert(stale and (y==133 or lines==1))','assert(stale)')
            src=src.replace('elseif y==131 then',f'elseif y<{where} then')
            src=src.replace('assert(#replaced==8)',f'assert(#replaced>0 and #replaced%{width}==0)')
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
        clean['missed']={}
        clean['sustained']={}
        from PIL import Image
        def save_pixels(folder):
            image=Image.frombytes('RGB',(256,239),(folder/'1.rgb').read_bytes())
            image.crop((0,7,256,231)).save(folder/'visible.png')
        save_pixels(path)
        tests=((132,224,4),(34,224,4),(34,132,4),
                              (34,40,4),(132,138,4),(34,132,2),(132,224,2))
        # Check the moved transition itself and keep the sustained
        # failure as a negative control, not part of the 6-line check.
        if build=='candidate':tests+=((129,135,4),(129,224,4))
        for y,limit,width in tests:
            label=f'y{y}_to_{limit}_b{width}'
            out=path/label
            target.invoke(out,build,feed,output,digest,(y,limit,width),poses)
            wrong=[]
            for i in range(1,len(frames)+1):
                a=(path/f'{i}.rgb').read_bytes()
                b=(out/f'{i}.rgb').read_bytes()
                assert len(a)==len(b)==256*239*3
                wrong.append(sum(a[k:k+3]!=b[k:k+3] for k in range(0,len(a),3)))
            print(label,'stale mismatch',wrong,flush=True)
            key='sustained' if width==4 and limit-y>6 else 'missed'
            clean[key][label]=wrong
            save_pixels(out)
    if build=='prior':
        assert min(clean['missed']['y132_to_138_b4'])>0
        assert min(clean['missed']['y132_to_224_b2'])>0
    elif build in ('hud','candidate'):
        assert all(not any(v) for v in clean['missed'].values())
    (path/'result.json').write_text(json.dumps(clean,indent=2)+'\n')


if __name__=='__main__':run(*sys.argv[1:])
