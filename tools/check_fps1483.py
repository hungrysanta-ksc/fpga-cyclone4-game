# SPDX-License-Identifier: MIT
"""PPU checkpoints plus bounded phase stress. Input snapshots stay local."""
from arm_fps1483 import OUT, PRIOR
from check_fps1482 import load, replay, CRC, save, rom, state, packet, blocks
from copy import deepcopy
import json, sys

def stress(frame, lines):
    # Clock a low-plane switch on otherwise ordinary cells in the repeated
    # band. Their pixel data must remain identical, even in the color case.
    p,pattern,pixels=deepcopy(frame)
    for y in lines:
        pos=y*33+3
        assert not any((v>>6)&8191==pos for v in p[3])
        tag=p[0][(p[1][y]>>3)*33+3]&16383
        p[3].append((tag<<19)|(pos<<6)|((p[1][y]&7)*9^1))
    p[3].sort(key=lambda e:e>>6&8191)
    return p,pattern,pixels

def variants():
    return [stress(load(497),range(25,45,2)),stress(load(500),[27,30,33,37,41,45,49,53])]

def cross():
    root=OUT/'fixed'
    ids=json.loads((root/'selectors.json').read_bytes())
    frames=variants()
    result={}
    for i,k in ids.items():
        encoder=packet if k in ['v4c','jbr','m5a','x5u','m12'] else blocks
        report=replay(root,'release',frames,int(i),encoder)
        assert [x['groups'] for x in report['steps']]==[0,38]
        result[i]=report['pixels_sha256']
        print(i,k,result[i],flush=True)
    assert len(set(result.values()))==1
    (root/'cross.json').write_text(json.dumps(result))

def check():
    root=OUT/'fixed'
    samples=[432,433,434,435,465,470,482,486,494,497,498,500]
    frames=[load(n) for n in samples]
    assert all(len(f[2])==57344 for f in frames)
    blank,color=variants()
    result=dict(samples=samples,previous={},guards={},boundaries={})
    # Palette index 4 is never visible (color zero). A nonuniform
    # palette must still take the full map path, even on a black image.
    edge=deepcopy(frames[9])
    edge[0][5][4]=1
    limits=[stress(edge,range(25,25+2*n,2)) for n in range(2,12)]
    game=save(CRC,3,1).read_bytes()[36:]
    assert len(game)==21264
    for mode in ('release','debug'):
        result['previous'][mode]=[replay(PRIOR/'fixed',mode,[f],expect_error=True) for f in (blank,color)]
        assert state(124,CRC,len(rom(CRC).read_bytes())-16,len(game),root=root,mode=mode,
                     has_battery=True,gameplay=game,header_battery=bool(rom(CRC).read_bytes()[6]&2),check_lengths=True)==game
        report=replay(root,mode,frames+[blank,blank,color,color,color,frames[-1],frames[0]])
        print(mode,report,flush=True)
        assert [x['groups'] for x in report['steps'][-7:]]==[0,0,38,38,38,30,29]
        result[mode]=report
        guards=[]
        for shift in (15,30):
            bad=deepcopy(color)
            bad[0][4][0]|=1<<shift
            guards.append(replay(root,mode,[bad],expect_error=True))
        guards.append(replay(root,mode,limits[-1:],expect_error=True))
        result['guards'][mode]=guards
        actual=replay(root,mode,limits[:-1])
        assert [x['groups'] for x in actual['steps']]==list(range(32,41))
        result['boundaries'][mode]=actual
    assert result['release']==result['debug']
    (root/'transition.json').write_text(json.dumps(result))

if __name__=='__main__':
    if 'cross' in sys.argv:cross()
    else:check()
