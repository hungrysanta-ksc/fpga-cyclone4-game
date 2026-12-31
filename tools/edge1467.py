# SPDX-License-Identifier: MIT
"""Replay the current 65816 client at native width and measure edge visibility."""
import json,sys
from struct import unpack
from unittest.mock import patch
from prepare_cart1467 import BASE,OUT
import check_battle1466 as battle
import receiver_hit1453 as snes
cpu=snes.cpu

# The 1458 receiver mirrors CH1 to CH4. Check both register writes.
from hashlib import sha256
def verify(path,variant,program,feed,output,digest,inject,poses):
    acks = []
    shown = []
    for line in (path/'events.csv').read_text().splitlines():
        _, k, value = line.split(',')
        if k == 'ack':
            acks.append(bytes.fromhex(value))
            assert acks[-1][0] in (0,1)
        if k == 'show':
            assert int(value)==len(shown)+1
            shown.append([])
        if k.startswith('reg'):
            shown[-1].append((int(value)//256, int(k[-1]), int(value)%256))
    assert len(acks) == len(feed.splitlines())
    assert len(shown) == len(output)
    pictures = {}
    frames = []
    for g,((page,scroll,oam),regs,nmi) in enumerate(zip(output,shown,poses,strict=True),1):
        def data(ext):
            return (path/f'{g}.{ext}').read_bytes()
        assert data('vram') == data('wram') == page, g
        if g>1:
            assert data('peer') == output[g-2][0]
        assert data('scroll')[:len(scroll)] == scroll
        assert data('oam') == oam
        expected=[]
        y=0
        for i in range(0,len(scroll),5):
            if not scroll[i]:
                break
            if y==131:
                seam=scroll[i+1:i+5]
            values=seam if inject and y in (132,133) else scroll[i+1:i+5]
            expected.extend([(y, offset//2, value) for offset,value in enumerate(values)]*2)
            y+=scroll[i]
        assert y==224
        assert regs == expected*2, (g,regs[:30],expected[:30])
        image = data('rgb')
        assert pictures.setdefault(nmi,image) == image
        frames.append(dict(g=g,nmi=nmi,hdma_entries_per_frame=len(regs)//16,rgb_sha256=sha256(image).hexdigest()))
    if not inject:
        assert len(set(pictures.values()))==(4 if len(poses)==18 else 1)
    info = dict(arm=variant,mode='release',program=sha256(program).hexdigest(),packets=len(acks),
                digest=digest,hdma_write_bytes=sum(map(len,shown)),frames=frames,
                scope='Mesen SNES MMIO receiver, full visible frame between ACKs; no physical timing')
    print('PASS',len(frames),'frames',len(acks),'packets',info['hdma_write_bytes'],'HDMA register writes')
    return info


def inset(pixels):
    img=bytearray(pixels)
    for y in range(136,184):
        i=y*256
        img[i+8:i+16]=pixels[i:i+8]
        img[i:i+8]=bytes([15])*8
    return bytes(img)

def run(root,n):
    path=OUT/'screens'/root.name/str(n)
    path.mkdir(parents=True,exist_ok=True)
    parts,pattern,pix=battle.pose('end',n,'fixed')
    expected=inset(pix) if root==OUT and n>=416 else pix
    frames=[(parts,pattern,expected)]*3
    def transport(arm,mode,seq):
        runner=cpu.Trial(arm,mode,cpu.layout(arm,mode))
        return dict(report=cpu.play(runner,191,seq,False,dirty_pages=[255,0,0]))
    with patch.object(snes.hit.base,'transfer',transport),patch.object(cpu.video,'upload',battle.masked):
        feed,out,digest=snes.stream(root/'trial','release',frames)
        assert snes.stream(root/'trial','debug',frames)==(feed,out,digest)
    with patch.object(snes,"verify",verify),patch.object(snes.c,'PROGRAM',BASE/'cool/board/sink-program.hex'):
        report=snes.invoke(path,root.name,feed,out,digest,False,[n]*len(frames))
    lut=unpack('<64H',cpu.video.palette())
    rgb=[bytes((c<<3)|(c>>2) for c in ((word>>shift)&31 for shift in (0,5,10))) for word in lut]
    for g in range(1,len(frames)+1):
        pixels=(path/f'{g}.rgb').read_bytes()[7*768:231*768]
        assert pixels==b''.join(rgb[x] for x in expected)
    report['border_x']=[x for x in range(16) if expected[152*256+x]!=15]
    print(n,report['border_x'])
    (path/'result.json').write_text(json.dumps(report))

if __name__=='__main__':
    for n in sys.argv[2:]:run(BASE if sys.argv[1]=='before' else OUT,int(n))
