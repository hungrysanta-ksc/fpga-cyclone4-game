# SPDX-License-Identifier: MIT
"""Compare alternating UI, fine-X fallback and flat split across both banks."""
from copy import deepcopy
from unittest.mock import patch
from PIL import Image
from replay_fps1444 import OUT,ARM,BASE,MODES,prev,pattern,cpu,original,sample,scroll_rows,json

def test(mode,key):
    src=sample("item0" if key=="item" else key)
    parts,pixels,ref=src
    flat=deepcopy(parts)
    flat[7]=[flat[5][0]]*256
    expected=bytearray(ref)
    expected[143*256:144*256]=bytes(flat[7])
    fine=deepcopy(parts)
    for i in range(144,224):fine[4][i]|=1<<30
    stages=[src,src,(fine,pixels,None),src,(flat,pixels,bytes(expected)),src,src]
    def draw(p,bank,scroll,oam,n):
        rows=scroll_rows(scroll)
        if p is fine:assert rows[144][0]&7
        if p is flat:
            assert len(scroll)<=1121
            # The flat raw row is now ordinary transparent tile zero.
            p=deepcopy(p[:7])+[[]]
            p[4][143]=0x1e<<36
        return original(p,bank,scroll,oam,n)
    digests=[]
    with patch.object(cpu,'picture',draw):
        for root in [BASE,ARM]:
            result=cpu.play(cpu.Trial(root,mode,cpu.layout(root,mode)),0x7d if key=='item' else 0xc1,stages,
                            dirty_pages=[255]+[0]*(len(stages)-1))
            digests.append(result['pixels_sha256'])
    assert digests[0]==digests[1]
    print(mode,key,digests[0],flush=True)
    return digests[0]

def toggle(mode):
    a=sample('menu')
    root=OUT/'cancel867'
    with patch.object(pattern,'PRIOR',root):
        b=prev.frame(root/'after','boss')
    assert a[2]!=b[2]
    assert Image.open(OUT/'menu790.png').tobytes()==Image.open(OUT/'menu964.png').tobytes()
    # The cancel shot matches the original command menu. Alternate it with
    # the target selection so neither buffer can rely on one frame ordering.
    stages=[a,b,a,a,b,b,a,b,a]
    masks=[255 if i==0 else sum(1<<j for j in range(8)
         if f[1][j*1024:(j+1)*1024]!=stages[i-1][1][j*1024:(j+1)*1024])
         for i,f in enumerate(stages)]
    def draw(p,bank,scroll,oam,n):
        rows=scroll_rows(scroll)
        assert set(rows[:143]+rows[144:])=={(0,0)}
        return original(p,bank,scroll,oam,n)
    with patch.object(cpu,'picture',draw):
        result=cpu.play(cpu.Trial(ARM,mode,cpu.layout(ARM,mode)),0xc1,stages,dirty_pages=masks)
    print(mode,'target',result['pixels_sha256'],flush=True)
    return dict(pixels=result['pixels_sha256'],frames=len(stages),dirty=masks)

if __name__=='__main__':
    import sys
    data={}
    for mode in MODES:
        if 'target' in sys.argv:data[mode]=toggle(mode)
        else:data[mode]={key:test(mode,key) for key in ('menu','item')}
    assert data['debug']==data['release']
    (OUT/('target.json' if 'target' in sys.argv else 'fallback.json')).write_text(json.dumps(data['debug'],indent=2)+'\n')
