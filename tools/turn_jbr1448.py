# SPDX-License-Identifier: MIT
"""Feed JBR's real slot plus directed scroll hints to both linked ARMs."""
import json
from unittest.mock import patch
from prepare_cart1448 import ARM,BASE,OUT,MODES
from replay_cart1446 import frame,cpu
from struct import unpack_from

def generate():
    data,pattern,pixels=frame('jbra')
    assert len(data[0])==957 and not data[3] and not data[7]
    yield (data,pattern,pixels)
    yield (data,pattern,pixels)
    origin=data[4][0]
    for x,y in [(0,-1)]*3+[(1,-1)]*3+[(2,-1)]*3+[(3,-1)]*3:
        parts=data[:]
        h=x+(origin&31)+((origin>>5)&32)
        v=(origin>>5&31)+y
        parts[0]=[data[0][((row+y)%29)*33+(col+x)%32] for row in range(29) for col in range(33)]
        parts[4]=[(w&~2047)|(h&31)|((h&32)<<5)|((v%30)<<5) for w in data[4]]
        yield parts,pattern,None

def test(arm,mode,frames):
    runner=cpu.Trial(arm,mode,cpu.layout(arm,mode))
    encode=cpu.video.blocks
    with patch.object(cpu,'DIRECT_COLUMNS',(*cpu.DIRECT_COLUMNS,198)),patch.object(cpu.video,'blocks',lambda data,generation:encode(data,generation=generation,wide=True)):
        r=cpu.play(runner,198,frames,mark_unchanged=False)
    strips=[]
    for q in runner.trace:
        if q[:3]==bytes([225,10,2]):
            seq,serial,g,base,size=unpack_from('<HIHHH',q,3)
            strips.append([seq,serial,g,base,size])
    print(arm.parent.name,mode,strips,r['pixels_sha256'],flush=True)
    return dict(frames=r['frames'],sha=r['pixels_sha256'],strips=strips)

def main():
    frames=list(generate())
    result=[test(root,mode,frames) for root in (BASE,ARM) for mode in MODES]
    assert result[0]['strips'] and all(v==result[0] for v in result)
    (OUT/'jbr-turn.json').write_text(json.dumps(result[0],indent=2)+'\n')
if __name__=='__main__':main()
