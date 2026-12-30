# SPDX-License-Identifier: MIT
"""Exercise a real ARM E9 and a moving map edge on the same generation."""
from unittest.mock import patch
import json
from replay_fps1432 import Trial, layout, video, play
from replay_fps1434 import receipt, cases
from scroll_fps1433 import fixture
from prepare_fps1435 import BASE, ARM, MODES, OUT


def test(mode,board,arm_root=ARM,edition_name='1435'):
    turn=fixture()['turn']
    # Replace CHR in one used group at the turn, with a matching receipt.
    # Attribute/scroll source comes from the save. This is a stress case,
    # not the exact physical path or a measured elapsed time.
    group=0
    def encode(data,generation):
        blocks=original(data,generation=generation)
        if generation==25:
            version,flags=receipt([group],True)
            hdr=bytearray(blocks[0])
            hdr[4:6]=version.to_bytes(2,'big')
            hdr[10]|=flags>>5
            hdr[11]|=(flags<<3)&255
            blocks[0]=bytes(hdr)
        return blocks
    original=video.blocks
    frames=[]
    for i,(data,pattern,_) in enumerate(turn):
        if i>=24:
            b=bytearray(pattern)
            for k in range(128):
                b[group*128+k]^=93
            pattern=bytes(b)
        frames.append((data,pattern,None))
    result={}
    for edition,arm in [('1434',BASE),(edition_name,arm_root)]:
        m=Trial(arm,mode,layout(arm,mode))
        with patch.object(video,'blocks',encode):
            r=play(m,board,frames)
        tx=m.trace
        starts=[i for i,q in enumerate(tx) if q[:2]==bytes([225,1])]+[len(tx)]
        commands=tx[starts[24]:starts[25]]
        events=[('E1.'+str(q[1])+'-'+str(q[2]) if q[0]==225 else hex(q[0])) for q in commands if q[0] in (225,233,234,232)]
        print(mode,board,edition,events[:32],flush=True)
        result[edition]=dict(pixels=r['pixels_sha256'],events=events,edge=r['trace'][24:26])
    assert result['1434']['pixels']==result[edition_name]['pixels']
    assert result['1434']['events'].index('0xe9')>1
    assert result[edition_name]['events'][1:3]==['0xe9','E1.10-2']
    for row in result[edition_name]['edge']:
        assert row[:3]==[91,1,1] and row[4]==28
    return result


if __name__=='__main__':
    runs=[test(m,b) for m in MODES for b in (0x84,0xb5)]
    assert all(v==runs[0] for v in runs)
    (OUT/'turn.json').write_text(json.dumps(runs[0],indent=2)+'\n')

    frames,groups=cases('north')
    original=video.blocks
    def encode(data,generation):
        blocks=original(data,generation=generation)
        gs=groups[generation-1]
        if gs:
            version,flags=receipt(gs,True)
            hdr=bytearray(blocks[0])
            assert hdr[4:6]==bytes([34,52]) and not hdr[11]&0xf8
            hdr[4:6]=version.to_bytes(2,'big')
            hdr[10]|=flags>>5
            hdr[11]|=(flags<<3)&255
            blocks[0]=bytes(hdr)
        return blocks
    runs=[]
    with patch.object(video,'blocks',encode):
        for mode in MODES:
            m=Trial(ARM,mode,layout(ARM,mode))
            runs.append(play(m,0x84,frames))
    assert runs[0]==runs[1] and runs[0]['frames']>=24
    assert runs[0]['pixels_sha256']==json.loads((BASE.parent/'north.json').read_bytes())['1434']['pixels']
    (OUT/'north.json').write_text(json.dumps(runs[0],indent=2)+'\n')
